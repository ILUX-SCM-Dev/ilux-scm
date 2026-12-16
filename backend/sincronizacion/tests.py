"""Cola del celular: reenvíos sin duplicar y paquete para trabajar sin señal (#25)."""

import uuid

from django.test import override_settings
from rest_framework.test import APIClient

from cuentas.permisos import OPERATIVO
from cuentas.pruebas import usuario
from remisiones.models import Remision
from remisiones.tests import TMP_MEDIA, ApiRemisionesTests, Base

from .models import AccionSincronizada


class ConRemisiones(Base):
    """Datos y ayudas de las pruebas de remisiones, sin volver a correr esas pruebas aquí."""

    payload = ApiRemisionesTests.payload
    firmar_payload = ApiRemisionesTests.firmar_payload

    def setUp(self):
        self.c = APIClient()
        self.c.force_authenticate(self.op)


@override_settings(MEDIA_ROOT=TMP_MEDIA)
class IdempotenciaTests(ConRemisiones):
    def test_reenviar_la_misma_accion_devuelve_la_misma_respuesta(self):
        clave = str(uuid.uuid4())
        p = self.firmar_payload()
        r1 = self.c.post("/api/remisiones/guardar/", p, format="json", HTTP_IDEMPOTENCY_KEY=clave)
        self.assertEqual(r1.status_code, 201, r1.content)
        # Se cortó la señal antes de recibir la respuesta: el celular reenvía la misma acción
        r2 = self.c.post("/api/remisiones/guardar/", p, format="json", HTTP_IDEMPOTENCY_KEY=clave)
        self.assertEqual((r2.status_code, r2["Idempotent-Replayed"]), (201, "true"))
        self.assertEqual(r2.json()["numero"], r1.json()["numero"])
        self.assertEqual(Remision.objects.count(), 1)
        self.assertEqual(AccionSincronizada.objects.get().estado_http, 201)

    def test_un_rechazo_tambien_se_guarda_y_se_repite_igual(self):
        clave = str(uuid.uuid4())
        malo = self.payload(proyecto=999999)
        r1 = self.c.post("/api/remisiones/guardar/", malo, format="json", HTTP_IDEMPOTENCY_KEY=clave)
        r2 = self.c.post("/api/remisiones/guardar/", malo, format="json", HTTP_IDEMPOTENCY_KEY=clave)
        self.assertEqual((r1.status_code, r2.status_code), (400, 400))
        self.assertEqual(r2["Idempotent-Replayed"], "true")

    def test_clave_invalida_o_de_otra_persona(self):
        r = self.c.post("/api/remisiones/guardar/", self.payload(), format="json", HTTP_IDEMPOTENCY_KEY="no-uuid")
        self.assertEqual(r.status_code, 400)
        clave = str(uuid.uuid4())
        self.c.post("/api/remisiones/guardar/", self.payload(), format="json", HTTP_IDEMPOTENCY_KEY=clave)
        otro = APIClient()
        otro.force_authenticate(usuario("al2", "ALMACEN"))
        r = otro.post("/api/remisiones/guardar/", self.payload(), format="json", HTTP_IDEMPOTENCY_KEY=clave)
        self.assertEqual(r.status_code, 409)

    def test_sin_cabecera_funciona_como_siempre(self):
        r = self.c.post("/api/remisiones/guardar/", self.payload(), format="json")
        self.assertEqual(r.status_code, 200)
        self.assertFalse(AccionSincronizada.objects.exists())

    def test_limpiar_borra_las_viejas(self):
        from datetime import timedelta

        from django.core.management import call_command
        from django.utils import timezone

        self.c.post("/api/remisiones/guardar/", self.payload(), format="json", HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))
        AccionSincronizada.objects.update(recibida_en=timezone.now() - timedelta(days=31))
        call_command("limpiar_sincronizacion", stdout=open("/dev/null", "w"))  # noqa: SIM115
        self.assertFalse(AccionSincronizada.objects.exists())


class PaqueteTests(ConRemisiones):
    def test_trae_lo_necesario_para_trabajar_sin_senal(self):
        c = APIClient()
        c.force_authenticate(usuario("op1", OPERATIVO))
        d = c.get("/api/sincronizacion/paquete/").json()
        self.assertEqual(
            set(d), {"generado", "empresa", "unidades", "catalogo", "proyectos", "clientes", "empleados", "remisiones"}
        )
        self.assertTrue({self.cable.codigo, self.tornillo.codigo} <= {m["codigo"] for m in d["catalogo"]})
        self.assertIn("MT", {u["codigo"] for u in d["unidades"]})
        self.assertEqual(APIClient().get("/api/sincronizacion/paquete/").status_code, 401)

    def test_login_y_yo_dicen_hasta_cuando_vale_la_sesion(self):
        c = APIClient()
        r = c.post("/api/auth/login/", {"username": "op", "password": "x"}, format="json").json()
        self.assertIn("sesion_vence", r["user"])
        self.assertIn("sesion_vence", c.get("/api/auth/yo/").json())
