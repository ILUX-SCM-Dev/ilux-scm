"""AUD-61: el límite de peticiones y la bitácora no confían en una cabecera que escribe el cliente."""

import re
from unittest import mock

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from rest_framework.throttling import ScopedRateThrottle, SimpleRateThrottle

from auditoria.models import Registro
from config.settings import base

CLAVE = "Clave-Buena-2026"
# Los de verdad: la configuración de pruebas los apaga
LIMITES = dict(base.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"])


@mock.patch.object(ScopedRateThrottle, "THROTTLE_RATES", {"login": "3/min"})
class IpDelClienteTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        get_user_model().objects.create_user("ana", password=CLAVE)
        self.n = 0

    def intentar(self, **cabeceras):
        """Un intento fallido, siempre con otro usuario: así frena el límite por IP y no el bloqueo por usuario."""
        self.n += 1
        datos = {"username": f"u{self.n}", "password": "mala"}
        return APIClient().post("/api/auth/login/", datos, format="json", headers=cabeceras).status_code

    def test_cambiar_x_forwarded_for_no_evita_el_limite(self):
        self.assertEqual([self.intentar(x_forwarded_for=f"1.2.3.{i}") for i in range(4)], [400, 400, 400, 429])

    @override_settings(CABECERA_IP="do-connecting-ip")
    def test_con_la_cabecera_del_proveedor_cada_cliente_tiene_su_limite(self):
        uno = [self.intentar(do_connecting_ip="190.0.0.1", x_forwarded_for=f"1.2.3.{i}") for i in range(4)]
        self.assertEqual(uno, [400, 400, 400, 429])
        self.assertEqual(self.intentar(do_connecting_ip="190.0.0.2"), 400)
        self.assertEqual(self.intentar(do_connecting_ip="2800:e2::1"), 400)
        ips = set(Registro.objects.filter(accion=Registro.Accion.INICIO_FALLIDO).values_list("ip", flat=True))
        self.assertEqual(ips, {"190.0.0.1", "190.0.0.2", "2800:e2::1"})

    @override_settings(CABECERA_IP="do-connecting-ip")
    def test_si_la_cabecera_falta_o_no_es_una_ip_se_usa_la_de_la_conexion(self):
        malas = [{}, {"do_connecting_ip": "<script>"}, {"do_connecting_ip": "1.2.3.4, 5.6.7.8"}]
        self.assertEqual([self.intentar(**c) for c in malas], [400, 400, 400])
        self.assertEqual(set(Registro.objects.values_list("ip", flat=True)), {"127.0.0.1"})
        self.assertEqual(self.intentar(), 429)

    def test_la_imagen_no_confia_en_cualquier_proxy(self):
        orden = (settings.BASE_DIR.parent / "Dockerfile").read_text(encoding="utf-8").split("CMD")[-1]
        self.assertIn("--no-proxy-headers", orden)
        self.assertNotIn("forwarded-allow-ips", orden)

    def test_las_conexiones_quietas_duran_mas_que_las_de_quien_esta_delante(self):
        """AUD-82: con los 5 s de fábrica, una petición que llegaba justo cuando la app cerraba la conexión fallaba."""
        orden = (settings.BASE_DIR.parent / "Dockerfile").read_text(encoding="utf-8").split("CMD")[-1]
        segundos = re.search(r'"--timeout-keep-alive", "(\d+)"', orden)
        self.assertGreater(int(segundos[1]) if segundos else 5, 60)


class LecturasPublicasTests(TestCase):
    """AUD-91: el nombre, el logo y el token CSRF no gastan el límite de quien no tiene sesión."""

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        p = mock.patch.object(SimpleRateThrottle, "THROTTLE_RATES", LIMITES)
        p.start()
        self.addCleanup(p.stop)

    def leer(self, ruta, veces=1):
        return {APIClient().get(ruta).status_code for _ in range(veces)}

    def test_una_oficina_con_una_sola_ip_no_se_queda_sin_logo_ni_sin_entrar(self):
        for ruta in ("/api/configuracion/publica/", "/api/configuracion/logo/", "/api/auth/csrf/"):
            self.assertNotIn(429, self.leer(ruta, 150), ruta)

    def test_siguen_teniendo_limite(self):
        with mock.patch.dict(LIMITES, publica="5/min"):
            self.assertEqual(self.leer("/api/configuracion/publica/", 5), {200})
            self.assertEqual(self.leer("/api/auth/csrf/"), {429})  # las tres comparten la cuenta

    def test_el_mensaje_del_limite_no_habla_de_solicitudes(self):
        """AUD-143: decía «Solicitud fue regulada (throttled)» y parecía hablar del pedido de la persona."""
        with mock.patch.dict(LIMITES, publica="1/min"):
            self.leer("/api/configuracion/publica/")
            r = APIClient().get("/api/configuracion/publica/")
        self.assertRegex(
            r.json()["detail"], r"^Hay muchas acciones seguidas\. Espera \d+ segundos y vuelve a intentarlo\.$"
        )
        self.assertEqual(r.json()["codigo"], "throttled")  # el código no cambia: la app decide con él

    def test_el_de_inicio_de_sesion_sigue_igual(self):
        self.leer("/api/configuracion/publica/", 150)
        self.assertEqual((LIMITES["anon"], LIMITES["login"]), ("120/min", "30/min"))
        intentos = [
            APIClient().post("/api/auth/login/", {"username": f"x{i}", "password": "mala"}, format="json").status_code
            for i in range(31)
        ]
        self.assertEqual(intentos, [400] * 30 + [429])
