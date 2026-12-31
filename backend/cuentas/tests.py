"""Sesión con cookie, CSRF, Argon2, bloqueo y límite de peticiones (D26, issue #62)."""

from datetime import timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework.throttling import ScopedRateThrottle

from cuentas.seguridad import MAX_INTENTOS

CLAVE = "Clave-Buena-2026"


class Base(TestCase):
    def setUp(self):
        cache.clear()
        self.user = get_user_model().objects.create_user("ana", password=CLAVE)
        self.c = APIClient()

    def login(self, clave=CLAVE, usuario="ana", c=None, **extra):
        c = c or self.c
        return c.post("/api/auth/login/", {"username": usuario, "password": clave}, format="json", **extra)


class SesionTests(Base):
    def test_login_deja_la_sesion_en_una_cookie_httponly(self):
        r = self.login()
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("token", r.data)
        cookie = r.cookies["sessionid"]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Lax")
        self.assertEqual(self.c.get("/api/auth/yo/").data["username"], "ana")

    def test_sin_sesion_responde_401_no_403(self):
        r = APIClient().get("/api/auth/yo/")
        self.assertEqual(r.status_code, 401)  # la PWA usa el 401 para pedir el inicio de sesión
        self.assertIn("WWW-Authenticate", r)

    def test_logout_cierra_la_sesion(self):
        self.login()
        self.assertEqual(self.c.post("/api/auth/logout/").status_code, 204)
        self.assertEqual(self.c.get("/api/auth/yo/").status_code, 401)

    def test_logout_sin_sesion_no_falla(self):
        self.assertEqual(APIClient().post("/api/auth/logout/").status_code, 204)

    def test_la_sesion_vence_a_las_horas_configuradas(self):
        antes = timezone.now()
        self.login()
        vence = self.c.session.get_expiry_date()
        self.assertAlmostEqual((vence - antes).total_seconds(), 12 * 3600, delta=60)

    def test_la_duracion_es_configurable(self):
        # La fija el administrador en la configuración de la empresa (#63)
        from configuracion.models import Empresa

        e = Empresa.actual()
        e.sesion_horas = 1
        e.save()
        antes = timezone.now()
        self.login()
        vence = self.c.session.get_expiry_date()
        self.assertAlmostEqual((vence - antes).total_seconds(), 3600, delta=60)

    def test_usarla_no_la_alarga(self):
        # No hay cierre por inactividad ni sesión que se renueva: vence a la hora fija de siempre
        self.login()
        vence = self.c.session.get_expiry_date()
        with mock.patch("django.utils.timezone.now", return_value=timezone.now() + timedelta(hours=3)):
            self.assertEqual(self.c.get("/api/auth/yo/").status_code, 200)
        self.assertEqual(self.c.session.get_expiry_date(), vence)

    def test_sesion_vencida_da_401(self):
        self.login()
        sesion = self.c.session
        sesion.set_expiry(timezone.now() - timedelta(minutes=1))
        sesion.save()
        self.assertEqual(self.c.get("/api/auth/yo/").status_code, 401)

    def test_usuario_desactivado_no_entra_y_pierde_su_sesion(self):
        self.login()
        self.user.is_active = False
        self.user.save()
        self.assertEqual(self.c.get("/api/auth/yo/").status_code, 401)
        self.assertEqual(self.login(c=APIClient()).status_code, 400)


class CsrfTests(Base):
    def setUp(self):
        super().setUp()
        self.c = APIClient(enforce_csrf_checks=True)

    def token(self):
        return self.c.cookies["csrftoken"].value

    def test_login_sin_token_csrf_se_rechaza_con_json(self):
        r = self.login()
        self.assertEqual(r.status_code, 403)
        self.assertIn("CSRF", r.json()["detail"])

    def test_flujo_de_la_pwa(self):
        self.assertEqual(self.c.get("/api/auth/csrf/").status_code, 204)
        self.assertEqual(self.login(HTTP_X_CSRFTOKEN=self.token()).status_code, 200)
        # Con sesión, lo que cambia datos exige el token; el login lo cambió, así que se vuelve a leer la cookie
        sin_token = self.c.post("/api/auth/logout/")
        self.assertEqual(sin_token.status_code, 403)
        self.assertIn("CSRF", sin_token.data["detail"])
        self.assertEqual(self.c.post("/api/auth/logout/", HTTP_X_CSRFTOKEN=self.token()).status_code, 204)

    def test_la_cookie_csrf_es_legible_por_la_pwa(self):
        r = self.c.get("/api/auth/csrf/")
        self.assertFalse(r.cookies["csrftoken"]["httponly"])

    @override_settings(SECURE_PROXY_SSL_HEADER=("HTTP_X_FORWARDED_PROTO", "https"))
    def test_detras_de_un_proxy_https_el_origen_se_acepta(self):
        # Caso del celular con npm run dev:https o del túnel: el proxy avisa que la conexión original era HTTPS
        cabeceras = {"HTTP_HOST": "192.168.1.20:5173", "HTTP_X_FORWARDED_PROTO": "https"}
        with self.settings(ALLOWED_HOSTS=["*"]):
            self.c.get("/api/auth/csrf/", **cabeceras)
            r = self.login(
                HTTP_X_CSRFTOKEN=self.token(), HTTP_ORIGIN="https://192.168.1.20:5173", secure=False, **cabeceras
            )
        self.assertEqual(r.status_code, 200, r.content)

    def test_un_origen_ajeno_se_rechaza(self):
        self.c.get("/api/auth/csrf/")
        r = self.login(HTTP_X_CSRFTOKEN=self.token(), HTTP_ORIGIN="https://otro-sitio.com")
        self.assertEqual(r.status_code, 403)


class ClavesTests(Base):
    def test_las_claves_nuevas_usan_argon2(self):
        self.assertTrue(self.user.password.startswith("argon2"))

    def test_una_clave_vieja_pasa_a_argon2_al_entrar(self):
        vieja = get_user_model().objects.create(username="luis", password=make_password(CLAVE, hasher="pbkdf2_sha256"))
        self.assertTrue(vieja.password.startswith("pbkdf2_sha256"))
        self.assertEqual(self.login(usuario="luis").status_code, 200)
        vieja.refresh_from_db()
        self.assertTrue(vieja.password.startswith("argon2"))


class BloqueoTests(Base):
    def test_bloquea_tras_los_intentos_fallidos_aun_con_clave_correcta(self):
        for _ in range(MAX_INTENTOS):
            self.assertEqual(self.login("mala").status_code, 400)
        r = self.login()
        self.assertEqual(r.status_code, 429)
        self.assertIn("minuto", r.data["detail"])

    def test_una_rafaga_simultanea_no_pasa_de_los_intentos_permitidos(self):
        """AUD-68: cada intento empieza antes de que termine el anterior, como si llegaran todos a la vez."""
        revisadas, respuestas = [], []

        def revisar(request, **datos):
            revisadas.append(datos["password"])
            if len(revisadas) < 12:
                respuestas.append(self.login(f"mala-{len(revisadas)}", c=APIClient()).status_code)
            return None

        with mock.patch("cuentas.api.authenticate", side_effect=revisar):
            respuestas.append(self.login("mala-0").status_code)
        self.assertEqual(len(revisadas), MAX_INTENTOS)
        self.assertEqual(sorted(respuestas), [400] * MAX_INTENTOS + [429])
        self.assertEqual(self.login().status_code, 429)

    def test_los_intentos_rechazados_no_alargan_la_espera(self):
        ahora = timezone.now()
        with mock.patch("cuentas.seguridad.timezone.now", return_value=ahora):  # sin depender de cuánto tarden
            for _ in range(MAX_INTENTOS):
                self.login("mala")
        with mock.patch("cuentas.seguridad.timezone.now", return_value=ahora + timedelta(minutes=10)):
            self.assertIn("5 minuto", self.login().data["detail"])
            self.assertIn("5 minuto", self.login().data["detail"])

    def test_un_login_correcto_reinicia_el_conteo(self):
        for _ in range(MAX_INTENTOS - 1):
            self.login("mala")
        self.assertEqual(self.login().status_code, 200)
        for _ in range(MAX_INTENTOS - 1):
            self.assertEqual(self.login("mala", c=APIClient()).status_code, 400)

    def test_el_bloqueo_es_por_usuario(self):
        for _ in range(MAX_INTENTOS):
            self.login("mala")
        get_user_model().objects.create_user("luis", password=CLAVE)
        self.assertEqual(self.login(usuario="luis").status_code, 200)

    def test_usuario_inexistente_tambien_se_bloquea_sin_revelar_si_existe(self):
        for _ in range(MAX_INTENTOS):
            self.assertEqual(self.login("x", "fantasma").status_code, 400)
        self.assertEqual(self.login("x", "fantasma").status_code, 429)


class MayusculasTests(Base):
    """AUD-131: «Operativo» con la clave correcta decía «Usuario o contraseña incorrectos»."""

    def test_el_usuario_no_distingue_mayusculas_ni_espacios_a_los_lados(self):
        for escrito in ("Ana", "ANA", " ana ", "aNa"):
            r = self.login(usuario=escrito, c=APIClient())
            self.assertEqual((r.status_code, r.data["user"]["username"]), (200, "ana"), escrito)
        self.assertEqual(self.login(CLAVE.lower(), "ana").status_code, 400)  # la contraseña sí las distingue

    def test_una_cuenta_creada_con_mayusculas_sigue_entrando(self):
        get_user_model().objects.create_user("JefeObra", password=CLAVE)
        for escrito in ("JefeObra", "jefeobra", "Jefeobra"):
            self.assertEqual(self.login(usuario=escrito, c=APIClient()).data["user"]["username"], "JefeObra")

    def test_si_dos_solo_cambian_en_las_mayusculas_entra_el_que_se_escribio(self):
        otra = get_user_model().objects.create_user("Ana", password="Otra-Clave-2026")
        self.assertEqual(self.login().data["user"]["id"], self.user.id)
        self.assertEqual(self.login("Otra-Clave-2026", "Ana", c=APIClient()).data["user"]["id"], otra.id)
        self.assertEqual(self.login(usuario="ANA", c=APIClient()).data["user"]["id"], self.user.id)

    def test_las_mayusculas_no_dan_mas_intentos_ni_revelan_quien_existe(self):
        for i in range(MAX_INTENTOS):
            self.assertEqual(
                self.login("mala", ["ana", "Ana"][i % 2]).data["detail"],
                self.login("mala", ["fantasma", "Fantasma"][i % 2]).data["detail"],
            )
        self.assertEqual(self.login(usuario="ANA").status_code, 429)


class MensajeDelBloqueoTests(Base):
    def test_dice_cuanto_esperar_y_a_quien_pedirle_ayuda_sin_segundos(self):
        ahora = timezone.now()
        with mock.patch("cuentas.seguridad.timezone.now", return_value=ahora):
            for _ in range(MAX_INTENTOS):
                self.login("mala")
        for pasan, texto in ((0, "15 minutos"), (13 * 60, "2 minutos"), (14 * 60 + 5, "1 minuto")):
            with mock.patch("cuentas.seguridad.timezone.now", return_value=ahora + timedelta(seconds=pasan)):
                r = self.login()
            esperado = f"Demasiados intentos. Espera {texto} o pídele a la líder de servicios una clave nueva."
            self.assertEqual((r.status_code, r.data["detail"]), (429, esperado))
            self.assertIn("Retry-After", r)

    def test_con_la_clave_nueva_entra_sin_esperar(self):
        from .permisos import LIDER
        from .pruebas import usuario

        otra = get_user_model().objects.create_user("luis", password=CLAVE)
        for u in ("Ana", otra.username):
            for _ in range(MAX_INTENTOS):
                self.login("mala", u)
        lider = APIClient()
        lider.force_authenticate(usuario("lid", LIDER))
        with self.captureOnCommitCallbacks(execute=True):
            r = lider.post(f"/api/usuarios/{self.user.id}/restablecer-clave/")
        self.assertEqual(self.login(r.json()["clave_temporal"]).status_code, 200)
        self.assertEqual(self.login(usuario="luis").status_code, 429)  # solo se le quita a esa persona


class DatosMalFormadosTests(Base):
    """AUD-69: con un usuario o una clave que no son texto respondía 500, incluso sin sesión."""

    def test_inicio_de_sesion(self):
        c = APIClient(raise_request_exception=False)
        for usuario, clave in [({"a": 1}, "x"), ([1], "x"), ("ana", {"a": 1}), ("ana", ["x"]), (5, "x"), ("ana", 5)]:
            with self.subTest(usuario=usuario, clave=clave):
                self.assertEqual(self.login(clave, usuario, c=c).status_code, 400)

    def test_cambiar_la_clave(self):
        c = APIClient(raise_request_exception=False)
        c.force_authenticate(self.user)
        for nueva in ({"a": 1}, ["x"], 5):
            r = c.post("/api/auth/cambiar-clave/", {"actual": CLAVE, "nueva": nueva}, format="json")
            self.assertEqual(r.status_code, 400, nueva)

    def test_una_clave_con_espacios_al_borde_sigue_sirviendo(self):
        self.user.set_password(" con espacios 2026 ")
        self.user.save()
        self.assertEqual(self.login(" con espacios 2026 ").status_code, 200)


class LimiteDePeticionesTests(Base):
    @mock.patch.object(ScopedRateThrottle, "THROTTLE_RATES", {"login": "3/min"})
    def test_el_inicio_de_sesion_tiene_limite_por_ip(self):
        for usuario in ("u1", "u2", "u3"):
            self.assertEqual(self.login("x", usuario).status_code, 400)
        r = self.login()  # usuarios distintos, misma IP: aquí frena el límite y no el bloqueo por usuario
        self.assertEqual(r.status_code, 429)
        self.assertIn("esta red", r.data["detail"])

    def test_la_api_tiene_limite_por_ip_y_por_usuario(self):
        from django.conf import settings

        clases = settings.REST_FRAMEWORK["DEFAULT_THROTTLE_CLASSES"]
        self.assertEqual(clases, ["config.red.LimiteAnonimo", "config.red.LimiteUsuario"])
