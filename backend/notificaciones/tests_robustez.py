"""AUD-07 y AUD-14 (auditoría 2): si Valkey o la capa de canales falla DESPUÉS de confirmar en PostgreSQL, la
operación ya hecha no se reporta como error, la notificación guardada sobrevive, un grupo caído no tapa a los
demás y el fallo queda en el log."""

import uuid
from unittest import mock

from django.db import transaction
from django.test import TestCase, TransactionTestCase
from rest_framework.test import APIClient

from catalogo.models import Grupo, Material
from cuentas.permisos import ADMIN, DIRECTOR, LIDER, OPERATIVO
from cuentas.pruebas import usuario
from proyectos.pruebas import proyecto
from solicitudes.models import Solicitud

from . import eventos
from .eventos import cerrar_conexiones, cerrar_sesion, publicar
from .models import Notificacion


class CapaCaida:
    """Capa de canales que falla en todos los grupos, o solo en los indicados."""

    def __init__(self, grupos_malos=None):
        self.malos = grupos_malos
        self.enviados = []

    async def group_send(self, grupo, mensaje):
        if self.malos is None or grupo in self.malos:
            raise ConnectionError("Valkey no responde")
        self.enviados.append(grupo)


class PublicacionRobustaTests(TransactionTestCase):
    """Con transacciones reales (TransactionTestCase): on_commit se ejecuta de verdad al confirmar."""

    def setUp(self):
        self.op = usuario("op", OPERATIVO)
        self.lider = usuario("lider", LIDER)
        usuario("dir", DIRECTOR)
        g = Grupo.objects.create(nombre="G")
        self.m = Material.objects.create(codigo="1", nombre="X", grupo=g, unidad="MT")
        self.p = proyecto("P")

    def enviar_solicitud(self):
        c = APIClient()
        c.force_authenticate(self.op)
        sid = str(uuid.uuid4())
        c.post(
            "/api/solicitudes/",
            {
                "id": sid,
                "proyecto": self.p.id,
                "fecha_requerida": "2030-01-01",
                "elementos": [{"material": self.m.id, "cantidad": "1"}],
            },
            format="json",
        )
        return sid, c.post(f"/api/solicitudes/{sid}/enviar/", {"version": 1}, format="json")

    def test_valkey_caido_despues_del_commit_no_convierte_el_exito_en_error(self):
        with mock.patch.object(eventos, "get_channel_layer", return_value=CapaCaida()):
            with self.assertLogs("scm.avisos", level="ERROR") as log:
                sid, r = self.enviar_solicitud()
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(Solicitud.objects.get(pk=sid).estado, "EN_REVISION")
        # La notificación guardada sobrevive: la líder la ve al pedirla a la API
        self.assertTrue(Notificacion.objects.filter(destinatario=self.lider, tipo="solicitud.enviada").exists())
        self.assertTrue(any("solicitud.enviada" in linea and "perfil_LIDER" in linea for linea in log.output))

    def test_un_grupo_caido_no_impide_publicar_a_los_demas(self):
        capa = CapaCaida(grupos_malos={"perfil_LIDER"})
        with mock.patch.object(eventos, "get_channel_layer", return_value=capa):
            with self.assertLogs("scm.avisos", level="ERROR"):
                with transaction.atomic():
                    publicar("solicitud.enviada", "x", perfiles=[LIDER, DIRECTOR], usuarios=[self.op.pk])
        self.assertEqual(sorted(capa.enviados), ["perfil_DIRECTOR", f"usuario_{self.op.pk}"])

    def test_rollback_no_publica_ni_guarda(self):
        capa = CapaCaida(grupos_malos=set())
        with mock.patch.object(eventos, "get_channel_layer", return_value=capa):
            try:
                with transaction.atomic():
                    publicar("solicitud.devuelta", "x", usuarios=[self.op.pk])
                    raise RuntimeError("falla la operación")
            except RuntimeError:
                pass
        self.assertEqual(capa.enviados, [])
        self.assertFalse(Notificacion.objects.exists())

    def test_sin_transaccion_tambien_es_robusto(self):
        # catalogo.views publica fuera de un atomic: on_commit se ejecuta en el acto
        with mock.patch.object(eventos, "get_channel_layer", return_value=CapaCaida()):
            with self.assertLogs("scm.avisos", level="ERROR"):
                publicar("catalogo.cambio", "*", todos=True)

    def test_los_errores_de_base_de_datos_y_validacion_no_se_ocultan(self):
        c = APIClient()
        c.force_authenticate(self.op)
        with mock.patch.object(eventos, "get_channel_layer", return_value=CapaCaida()):
            r = c.post(f"/api/solicitudes/{uuid.uuid4()}/enviar/", {"version": 1}, format="json")
        self.assertEqual(r.status_code, 404)
        sid = str(uuid.uuid4())
        c.post("/api/solicitudes/", {"id": sid}, format="json")
        with mock.patch.object(eventos, "get_channel_layer", return_value=CapaCaida()):
            r = c.post(f"/api/solicitudes/{sid}/enviar/", {"version": 1}, format="json")
        self.assertEqual(r.status_code, 400)  # faltan proyecto, fecha y elementos

    def test_recuperacion_cuando_vuelve_valkey(self):
        with mock.patch.object(eventos, "get_channel_layer", return_value=CapaCaida()):
            with self.assertLogs("scm.avisos", level="ERROR"):
                self.enviar_solicitud()
        # Valkey volvió: el siguiente aviso sale normal y la notificación perdida en vivo sigue en la API
        capa = CapaCaida(grupos_malos=set())
        with mock.patch.object(eventos, "get_channel_layer", return_value=capa):
            self.enviar_solicitud()
        self.assertIn("perfil_LIDER", capa.enviados)
        c = APIClient()
        c.force_authenticate(self.lider)
        self.assertEqual(c.get("/api/notificaciones/").json()["no_leidas"], 2)


class SesionesConValkeyCaidoTests(TestCase):
    """AUD-14: logout, desactivar y cambiar perfil funcionan aunque la capa de canales no responda."""

    def setUp(self):
        self.admin = usuario("adm", ADMIN)
        self.op = usuario("op2", OPERATIVO, password="Clave-Buena-2026")

    def test_logout_responde_204_aunque_valkey_este_caido(self):
        self.client.force_login(self.op)
        with mock.patch.object(eventos, "get_channel_layer", return_value=CapaCaida()):
            with self.assertLogs("scm.avisos", level="ERROR"):
                r = self.client.post("/api/auth/logout/")
        self.assertEqual(r.status_code, 204)
        self.assertEqual(self.client.get("/api/auth/yo/").status_code, 401)

    def test_desactivar_y_cambiar_perfil_con_valkey_caido(self):
        c = APIClient()
        c.force_authenticate(self.admin)
        with mock.patch.object(eventos, "get_channel_layer", return_value=CapaCaida()):
            with self.assertLogs("scm.avisos", level="ERROR"):
                with self.captureOnCommitCallbacks(execute=True):
                    r1 = c.patch(f"/api/usuarios/{self.op.pk}/", {"perfil": "ALMACEN"}, format="json")
                with self.captureOnCommitCallbacks(execute=True):
                    r2 = c.post(f"/api/usuarios/{self.op.pk}/desactivar/", {}, format="json")
        self.assertEqual((r1.status_code, r2.status_code), (200, 200), (r1.content, r2.content))
        self.op.refresh_from_db()
        self.assertFalse(self.op.is_active)

    def test_cerrar_conexiones_y_sesion_no_lanzan(self):
        with mock.patch.object(eventos, "get_channel_layer", return_value=CapaCaida()):
            with self.assertLogs("scm.avisos", level="ERROR"):
                cerrar_conexiones(self.op.pk)
                cerrar_sesion("abc")
