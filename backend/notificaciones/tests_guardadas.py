"""Notificaciones guardadas y API (#66, D22)."""

import io
import uuid
from unittest import mock

from django.db import transaction
from django.test import TestCase
from rest_framework.test import APIClient

from catalogo.models import Grupo, Material
from cuentas.permisos import ALMACEN, DIRECTOR, LIDER, OPERATIVO
from cuentas.pruebas import usuario
from proyectos.pruebas import proyecto

from .eventos import publicar
from .models import Notificacion


class GuardadasTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.op = usuario("op", OPERATIVO)
        cls.lider = usuario("lider", LIDER)
        cls.dir = usuario("dir", DIRECTOR)
        cls.alm = usuario("alm", ALMACEN)
        cls.inactivo = usuario("viejo", LIDER, is_active=False)

    def como(self, u):
        c = APIClient()
        c.force_authenticate(u)
        return c

    def test_los_avisos_dirigidos_se_guardan_para_cada_destinatario_activo(self):
        with self.captureOnCommitCallbacks(execute=False):
            publicar("solicitud.enviada", "abc", perfiles=[LIDER, DIRECTOR], usuarios=[self.lider.pk])
        dest = sorted(Notificacion.objects.values_list("destinatario__username", flat=True))
        self.assertEqual(dest, ["dir", "lider"])  # sin repetir a la líder y sin el usuario inactivo

    def test_los_de_refresco_no_se_guardan(self):
        with self.captureOnCommitCallbacks(execute=False):
            publicar("catalogo.cambio", "*", todos=True)
            publicar("solicitud.cambio", "abc", usuarios=[self.op.pk], perfiles=[LIDER])
        self.assertFalse(Notificacion.objects.exists())

    def test_si_la_transaccion_se_deshace_no_queda_notificacion(self):
        try:
            with transaction.atomic():
                publicar("solicitud.devuelta", "abc", usuarios=[self.op.pk])
                raise RuntimeError("falla después")
        except RuntimeError:
            pass
        self.assertFalse(Notificacion.objects.exists())

    def test_el_flujo_de_una_solicitud_deja_las_notificaciones_de_la_tabla(self):
        g = Grupo.objects.create(nombre="G")
        m = Material.objects.create(codigo="1", nombre="X", grupo=g, unidad="MT")
        sid = str(uuid.uuid4())
        datos = {
            "id": sid,
            "proyecto": proyecto("P").id,
            "fecha_requerida": "2030-01-01",
            "elementos": [{"material": m.id, "cantidad": "1"}],
        }
        self.como(self.op).post("/api/solicitudes/", datos, format="json")
        with mock.patch("notificaciones.eventos.async_to_sync"):
            r = self.como(self.op).post(f"/api/solicitudes/{sid}/enviar/", {"version": 1}, format="json")
        self.assertEqual(r.status_code, 200)
        numero = r.json()["numero"]
        d = self.como(self.lider).get("/api/notificaciones/").json()
        self.assertEqual(d["no_leidas"], 1)
        self.assertEqual(
            (d["results"][0]["tipo"], d["results"][0]["numero"], d["results"][0]["texto"]),
            ("solicitud.enviada", numero, "Nueva solicitud para revisar"),
        )
        self.assertEqual(self.como(self.op).get("/api/notificaciones/").json()["no_leidas"], 0)
        self.assertEqual(self.como(self.alm).get("/api/notificaciones/").json()["no_leidas"], 0)

    def test_leer_solo_las_propias(self):
        with self.captureOnCommitCallbacks(execute=False):
            publicar("solicitud.devuelta", "a", usuarios=[self.op.pk])
            publicar("solicitud.devuelta", "b", usuarios=[self.op.pk])
            publicar("solicitud.enviada", "c", perfiles=[LIDER])
        ajena = Notificacion.objects.get(destinatario=self.lider)
        propia = Notificacion.objects.filter(destinatario=self.op).first()
        r = self.como(self.op).post("/api/notificaciones/leer/", {"ids": [propia.pk, ajena.pk]}, format="json")
        self.assertEqual(r.json()["marcadas"], 1)
        ajena.refresh_from_db()
        self.assertIsNone(ajena.leida_en)
        d = self.como(self.op).get("/api/notificaciones/?no_leidas=1").json()
        self.assertEqual((d["no_leidas"], len(d["results"])), (1, 1))
        self.como(self.op).post("/api/notificaciones/leer/", {"todas": True}, format="json")
        self.assertEqual(self.como(self.op).get("/api/notificaciones/").json()["no_leidas"], 0)
        self.assertEqual(APIClient().get("/api/notificaciones/").status_code, 401)

    def test_limpieza_borra_las_leidas_viejas(self):
        from datetime import timedelta

        from django.core.management import call_command
        from django.utils import timezone

        with self.captureOnCommitCallbacks(execute=False):
            publicar("solicitud.devuelta", "a", usuarios=[self.op.pk])
            publicar("solicitud.devuelta", "b", usuarios=[self.op.pk])
        vieja, nueva = Notificacion.objects.order_by("id")
        Notificacion.objects.filter(pk=vieja.pk).update(leida_en=timezone.now() - timedelta(days=100))
        call_command("limpiar_sincronizacion", stdout=io.StringIO())
        self.assertEqual(list(Notificacion.objects.values_list("pk", flat=True)), [nueva.pk])
