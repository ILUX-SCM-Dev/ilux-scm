import datetime
import uuid
from decimal import Decimal
from unittest import skipUnless

from django.contrib.auth.models import User
from django.core.cache import cache
from django.db import connection, transaction
from django.db.models import ProtectedError
from django.db.utils import DatabaseError
from django.test import RequestFactory, TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from cuentas.seguridad import MAX_INTENTOS

from .models import BitacoraInmutable, Registro
from .servicios import diferencias, instantanea, registrar

CLAVE = "Clave-de-prueba-2026"


class RegistrarTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("ana", password=CLAVE, first_name="Ana")

    def test_guarda_usuario_objeto_ip_y_dispositivo(self):
        req = RequestFactory().post("/x", REMOTE_ADDR="10.0.0.7", HTTP_USER_AGENT="Celular de prueba")
        req.user = self.user
        r = registrar(
            Registro.Accion.MODIFICAR, objeto=self.user, cambios={"first_name": ["Ana", "Ana M."]}, request=req
        )
        r.refresh_from_db()
        self.assertEqual(r.usuario, self.user)
        self.assertEqual(r.usuario_texto, "ana")
        self.assertEqual(r.modelo, "auth.User")
        self.assertEqual(r.objeto_id, str(self.user.pk))
        self.assertEqual(r.ip, "10.0.0.7")
        self.assertEqual(r.dispositivo, "Celular de prueba")
        self.assertEqual(r.cambios, {"first_name": ["Ana", "Ana M."]})

    def test_no_confia_en_x_forwarded_for(self):
        # La IP real la pone Uvicorn en REMOTE_ADDR; la cabecera la puede escribir cualquiera
        req = RequestFactory().get("/x", REMOTE_ADDR="10.0.0.7", HTTP_X_FORWARDED_FOR="1.2.3.4")
        req.user = self.user
        self.assertEqual(registrar(Registro.Accion.FIRMAR, request=req).ip, "10.0.0.7")

    def test_valores_raros_quedan_en_json(self):
        hora = timezone.now()
        r = registrar(
            Registro.Accion.CREAR,
            usuario=self.user,
            cambios={
                "cantidad": Decimal("1.50"),
                "fecha": datetime.date(2027, 1, 20),
                "id": uuid.UUID(int=1),
                "u": self.user,
                "h": hora,
            },
        )
        r.refresh_from_db()
        self.assertEqual(r.cambios["cantidad"], "1.50")
        self.assertEqual(r.cambios["fecha"], "2027-01-20")
        self.assertEqual(r.cambios["id"], str(uuid.UUID(int=1)))
        self.assertEqual(r.cambios["u"], {"id": self.user.pk, "texto": "ana"})

    def test_hora_del_celular_para_lo_hecho_sin_senal(self):
        hace_una_hora = timezone.now() - datetime.timedelta(hours=1)
        r = registrar(Registro.Accion.RECIBIR, usuario=self.user, fecha_dispositivo=hace_una_hora)
        self.assertEqual(r.fecha_dispositivo, hace_una_hora)
        self.assertGreater(r.fecha, hace_una_hora)

    def test_diferencias_solo_lo_que_cambio(self):
        antes = instantanea(self.user, ["first_name", "last_name", "is_active"])
        self.user.first_name, self.user.is_active = "Ana María", False
        despues = instantanea(self.user, ["first_name", "last_name", "is_active"])
        self.assertEqual(diferencias(antes, despues), {"first_name": ["Ana", "Ana María"], "is_active": [True, False]})

    def test_si_la_transaccion_falla_no_queda_registro(self):
        try:
            with transaction.atomic():
                registrar(Registro.Accion.CREAR, usuario=self.user)
                raise ValueError("falla después")
        except ValueError:
            pass
        self.assertFalse(Registro.objects.exists())


class SoloAgregarTests(TestCase):
    def setUp(self):
        self.r = registrar(Registro.Accion.CREAR, usuario_texto="sistema")

    def test_el_modelo_no_deja_modificar_ni_borrar(self):
        self.r.detalle = "cambiado"
        with self.assertRaises(BitacoraInmutable):
            self.r.save()
        with self.assertRaises(BitacoraInmutable):
            self.r.delete()

    def test_el_queryset_no_deja_modificar_ni_borrar_en_bloque(self):
        with self.assertRaises(BitacoraInmutable):
            Registro.objects.all().update(detalle="x")
        with self.assertRaises(BitacoraInmutable):
            Registro.objects.all().delete()

    @skipUnless(connection.vendor == "postgresql", "el trigger solo existe en PostgreSQL")
    def test_la_base_rechaza_update_y_delete_aunque_se_salte_django(self):
        for sql in ("UPDATE auditoria_registro SET detalle = 'x'", "DELETE FROM auditoria_registro"):
            with self.subTest(sql=sql), self.assertRaises(DatabaseError), transaction.atomic():
                with connection.cursor() as c:
                    c.execute(sql)
        self.assertEqual(Registro.objects.get().detalle, "")

    def test_borrar_un_usuario_con_historial_tampoco_pasa(self):
        u = User.objects.create_user("beto", password=CLAVE)
        registrar(Registro.Accion.INICIAR_SESION, usuario=u)
        with self.assertRaises(ProtectedError), transaction.atomic():
            u.delete()  # PROTECT: los usuarios se desactivan, no se borran (D26)


class SesionEnLaBitacoraTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user("ana", password=CLAVE)
        self.c = APIClient()

    def _login(self, clave):
        return self.c.post("/api/auth/login/", {"username": "ana", "password": clave}, format="json")

    def test_inicio_y_cierre(self):
        self.assertEqual(self._login(CLAVE).status_code, 200)
        self.assertEqual(self.c.post("/api/auth/logout/").status_code, 204)
        acciones = list(Registro.objects.order_by("id").values_list("accion", "usuario_texto"))
        self.assertEqual(acciones, [(Registro.Accion.INICIAR_SESION, "ana"), (Registro.Accion.CERRAR_SESION, "ana")])

    def test_intentos_fallidos_y_bloqueo(self):
        for _ in range(MAX_INTENTOS):
            self.assertEqual(self._login("mala").status_code, 400)
        fallidos = Registro.objects.filter(accion=Registro.Accion.INICIO_FALLIDO)
        self.assertEqual(fallidos.count(), MAX_INTENTOS)
        self.assertTrue(all(r.usuario is None and r.usuario_texto == "ana" for r in fallidos))
        self.assertEqual(Registro.objects.filter(accion=Registro.Accion.BLOQUEO).count(), 1)

    def test_usuario_inexistente_tambien_queda(self):
        self.c.post("/api/auth/login/", {"username": "noexiste", "password": "x"}, format="json")
        self.assertTrue(
            Registro.objects.filter(accion=Registro.Accion.INICIO_FALLIDO, usuario_texto="noexiste").exists()
        )
