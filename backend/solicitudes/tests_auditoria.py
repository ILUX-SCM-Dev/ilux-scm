"""Regresiones de la auditoría del 16 dic sobre #27 y #65.

AUD-05 integridad antes de autorizar · AUD-07 versión obligatoria · AUD-08 avisos · permisos tras cambiar de perfil.
"""

import shutil
import tempfile
import uuid
from unittest import mock

from django.contrib.auth.models import Group
from django.test import override_settings
from rest_framework.test import APIClient, APITestCase

from catalogo.models import Grupo, Material
from cuentas.permisos import ADMIN, ALMACEN, DIRECTOR, LIDER, OPERATIVO
from cuentas.pruebas import usuario
from proyectos.pruebas import proyecto
from remisiones.tests import png_b64

from .models import Autorizacion, Solicitud

E = Solicitud.Estado
TMP_MEDIA = tempfile.mkdtemp(prefix="scm-sol-aud-")


@override_settings(MEDIA_ROOT=TMP_MEDIA)
class Base(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.op = usuario("op", OPERATIVO)
        cls.lider = usuario("lider", LIDER)
        cls.dir = usuario("dir", DIRECTOR)
        cls.admin = usuario("adm", ADMIN)
        cls.alm = usuario("alm", ALMACEN)
        g = Grupo.objects.create(nombre="G")
        cls.cable = Material.objects.create(codigo="100", nombre="CABLE", grupo=g, unidad="MT")
        cls.proy = proyecto("Obra", cliente="Cliente Uno")

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TMP_MEDIA, ignore_errors=True)

    def como(self, u):
        c = APIClient()
        c.force_authenticate(u)
        return c

    def recargar(self, u):
        return type(u).objects.get(pk=u.pk)

    def detalle(self, s, u=None):
        return self.como(u or self.op).get(f"/api/solicitudes/{s['id']}/").json()

    def enviada(self, **kw):
        d = {
            "id": str(uuid.uuid4()),
            "proyecto": self.proy.id,
            "fecha_requerida": "2027-02-01",
            "elementos": [{"material": self.cable.id, "cantidad": "3"}],
            **kw,
        }
        c = self.como(self.op)
        s = c.post("/api/solicitudes/", d, format="json").json()
        r = c.post(f"/api/solicitudes/{s['id']}/enviar/", {"version": s["version"]}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        return r.json()

    def accion(self, u, s, nombre, **datos):
        s = self.detalle(s, u)
        return self.como(u).post(
            f"/api/solicitudes/{s['id']}/{nombre}/", {"version": s["version"], **datos}, format="json"
        )

    def editar(self, u, s, **datos):
        version = datos.pop("version", None) or self.detalle(s, u)["version"]
        return self.como(u).patch(f"/api/solicitudes/{s['id']}/", {"version": version, **datos}, format="json")


class IntegridadTests(Base):
    """AUD-05: una solicitud sin elementos nunca llega a almacén."""

    def test_la_lider_no_puede_dejarla_sin_elementos(self):
        s = self.enviada()
        r = self.editar(self.lider, s, elementos=[])
        self.assertEqual(r.status_code, 400)
        self.assertIn("elementos", r.json()["errores"])
        self.assertEqual(len(self.detalle(s)["elementos"]), 1)
        r = self.editar(self.lider, s, fecha_requerida=None)
        self.assertEqual(r.status_code, 400)

    def preparar_vacia(self, **kw):
        """Simula datos inválidos que llegaron por otra vía (una migración, la base a mano): la regla se revalida."""
        s = self.enviada(**kw)
        Solicitud.objects.get(pk=s["id"]).elementos.all().delete()
        return s

    def test_aprobar_y_firmar_revalida_y_no_deja_firma_ni_aviso(self):
        s = self.preparar_vacia()
        with mock.patch("solicitudes.servicios.publicar") as pub:
            r = self.accion(self.lider, s, "aprobar-revision", firma=png_b64())
        self.assertEqual(r.status_code, 400)
        self.assertIn("elementos", r.json()["errores"])
        pub.assert_not_called()
        self.assertFalse(Autorizacion.objects.exists())
        self.assertEqual(self.detalle(s)["estado"], E.EN_REVISION)

    def test_aprobar_sin_firma_tambien_revalida(self):
        s = self.preparar_vacia()
        self.assertEqual(self.accion(self.lider, s, "aprobar-revision").status_code, 400)

    def test_firma_del_director_revalida(self):
        s = self.enviada()
        self.accion(self.lider, s, "aprobar-revision")
        Solicitud.objects.get(pk=s["id"]).elementos.all().delete()
        r = self.accion(self.dir, s, "firmar", firma=png_b64())
        self.assertEqual(r.status_code, 400)
        self.assertFalse(Autorizacion.objects.exists())
        self.assertEqual(self.detalle(s)["estado"], E.PENDIENTE_AUTORIZACION)

    def test_aprobacion_del_cliente_revalida(self):
        s = self.enviada(tipo_cotizacion=True)
        self.accion(self.lider, s, "aprobar-revision")
        Solicitud.objects.get(pk=s["id"]).elementos.all().delete()
        self.assertEqual(self.accion(self.lider, s, "aprobacion-cliente").status_code, 400)
        self.assertEqual(self.detalle(s)["estado"], E.PENDIENTE_APROBACION_CLIENTE)

    def test_solicitud_valida_pasa_y_el_original_no_cambia(self):
        s = self.enviada()
        self.editar(self.lider, s, elementos=[{"material": self.cable.id, "cantidad": "1"}])
        r = self.accion(self.lider, s, "aprobar-revision", firma=png_b64())
        self.assertEqual((r.status_code, r.json()["estado"]), (200, E.AUTORIZADA))
        self.assertEqual(r.json()["original"]["elementos"][0]["cantidad"], "3.00")

    def test_un_borrador_si_puede_quedar_incompleto(self):
        c = self.como(self.op)
        s = c.post("/api/solicitudes/", {"observaciones": "luego"}, format="json").json()
        r = c.patch(f"/api/solicitudes/{s['id']}/", {"version": s["version"], "elementos": []}, format="json")
        self.assertEqual(r.status_code, 200, r.content)

    def test_la_firma_guarda_su_huella(self):
        s = self.enviada()
        self.accion(self.lider, s, "aprobar-revision", firma=png_b64())
        a = Autorizacion.objects.get()
        import hashlib

        self.assertEqual(a.sha256, hashlib.sha256(bytes(a.imagen_firma.png)).hexdigest())
        self.assertEqual(a.sha256, a.imagen_firma.sha256)


class VersionTests(Base):
    """AUD-07: todo PATCH y toda acción mandan la versión que tenía la pantalla."""

    def test_sin_version_es_error_de_validacion(self):
        s = self.enviada()
        c = self.como(self.lider)
        r = c.patch(f"/api/solicitudes/{s['id']}/", {"observaciones": "x"}, format="json")
        self.assertEqual((r.status_code, r.json()["codigo"]), (400, "validacion"))
        self.assertIn("version", r.json()["errores"])
        for accion in ("devolver", "aprobar-revision", "cancelar"):
            r = c.post(f"/api/solicitudes/{s['id']}/{accion}/", {"comentario": "x", "motivo": "x"}, format="json")
            self.assertEqual(r.status_code, 400, accion)
            self.assertIn("version", r.json()["errores"])
        r = c.patch(f"/api/solicitudes/{s['id']}/", {"version": "dos", "observaciones": "x"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_version_vieja_da_409_version_y_no_cambia_nada(self):
        s = self.enviada()
        r1 = self.editar(self.lider, s, observaciones="primera", version=s["version"])
        self.assertEqual(r1.status_code, 200)
        r2 = self.editar(self.lider, s, observaciones="segunda", version=s["version"])  # pantalla vieja
        self.assertEqual((r2.status_code, r2.json()["codigo"]), (409, "version"))
        self.assertEqual(self.detalle(s)["observaciones"], "primera")
        r = self.como(self.lider).post(
            f"/api/solicitudes/{s['id']}/devolver/", {"version": s["version"], "comentario": "x"}, format="json"
        )
        self.assertEqual((r.status_code, r.json()["codigo"]), (409, "version"))

    def test_cada_edicion_aceptada_sube_la_version_aunque_no_cambie_nada(self):
        """La cola sin conexión puede predecir la versión: cada acción aceptada sube exactamente una."""
        s = self.enviada()
        r = self.editar(self.lider, s, observaciones="", version=s["version"])
        self.assertEqual(r.json()["version"], s["version"] + 1)

    def test_reenviar_una_accion_que_ya_subio_la_version_devuelve_lo_mismo(self):
        s = self.enviada()
        clave = str(uuid.uuid4())
        c = self.como(self.lider)
        datos = {"version": s["version"], "comentario": "Falta el tablero"}
        r1 = c.post(f"/api/solicitudes/{s['id']}/devolver/", datos, format="json", HTTP_IDEMPOTENCY_KEY=clave)
        r2 = c.post(f"/api/solicitudes/{s['id']}/devolver/", datos, format="json", HTTP_IDEMPOTENCY_KEY=clave)
        self.assertEqual((r1.status_code, r2.status_code, r2["Idempotent-Replayed"]), (200, 200, "true"))
        self.assertEqual(r1.json()["version"], r2.json()["version"])

    def test_proyectos_y_clientes_tambien_exigen_version(self):
        c = self.como(self.lider)
        url = f"/api/proyectos/{self.proy.id}/"
        v = c.get(url).json()["version"]
        self.assertEqual(c.patch(url, {"codigo": "A-1"}, format="json").status_code, 400)
        self.assertEqual(c.patch(url, {"codigo": "A-1", "version": v}, format="json").status_code, 200)
        r = c.patch(url, {"codigo": "A-2", "version": v}, format="json")
        self.assertEqual((r.status_code, r.json()["codigo"]), (409, "version"))
        cli = f"/api/clientes/{self.proy.cliente_id}/"
        v = c.get(cli).json()["version"]
        self.assertEqual(c.patch(cli, {"nit": "9"}, format="json").status_code, 400)
        self.assertEqual(c.patch(cli, {"nit": "9", "version": v}, format="json").status_code, 200)


class AvisosTests(Base):
    """AUD-08: cada cambio de estado avisa a quienes ven la solicitud (para refrescar), además de las notificaciones
    dirigidas de la tabla de 02-estados. Solo después del commit."""

    def test_toda_transicion_publica_cambio_y_pendiente_de_cliente_tambien(self):
        s = self.enviada(tipo_cotizacion=True)
        with mock.patch("solicitudes.servicios.publicar") as pub:
            self.accion(self.lider, s, "aprobar-revision")
        tipos = [c.args[0] for c in pub.call_args_list]
        self.assertEqual(tipos, ["solicitud.cambio"])
        kw = pub.call_args.kwargs
        self.assertEqual((kw["usuarios"], kw["perfiles"]), ([self.op.id], [LIDER, DIRECTOR, ADMIN]))

    def test_autorizada_incluye_a_almacen_en_el_refresco(self):
        s = self.enviada()
        with mock.patch("solicitudes.servicios.publicar") as pub:
            self.accion(self.lider, s, "aprobar-revision", firma=png_b64())
        cambio = next(c for c in pub.call_args_list if c.args[0] == "solicitud.cambio")
        self.assertIn(ALMACEN, cambio.kwargs["perfiles"])
        self.assertIn("solicitud.autorizada", [c.args[0] for c in pub.call_args_list])

    def test_los_avisos_salen_despues_del_commit_y_un_rechazo_no_avisa(self):
        s = self.enviada()
        with mock.patch("notificaciones.eventos.async_to_sync") as enviar:
            with self.captureOnCommitCallbacks(execute=False) as callbacks:
                self.accion(self.lider, s, "devolver", comentario="")  # rechazada: sin comentario
            self.assertEqual(callbacks, [])
            with self.captureOnCommitCallbacks(execute=False) as callbacks:
                self.accion(self.lider, s, "devolver", comentario="Falta algo")
            self.assertTrue(callbacks)
            enviar.assert_not_called()  # todavía no: espera el commit


class PerfilTests(Base):
    """Permisos tras cambiar de perfil: se miran en cada petición, no en lo que tenía al crear."""

    def test_si_el_solicitante_deja_de_ser_operativo_ya_no_edita_ni_envia(self):
        c = self.como(self.op)
        s = c.post(
            "/api/solicitudes/",
            {
                "proyecto": self.proy.id,
                "fecha_requerida": "2027-02-01",
                "elementos": [{"material": self.cable.id, "cantidad": "1"}],
            },
            format="json",
        ).json()
        self.op.groups.set([Group.objects.get(name=ALMACEN)])
        c = self.como(self.recargar(self.op))  # cada petición real trae el usuario de la base
        r = c.patch(f"/api/solicitudes/{s['id']}/", {"version": 1, "observaciones": "x"}, format="json")
        self.assertEqual(r.status_code, 403)
        self.assertEqual(c.post(f"/api/solicitudes/{s['id']}/enviar/", {"version": 1}, format="json").status_code, 403)
        self.op.groups.set([Group.objects.get(name=OPERATIVO)])
        c = self.como(self.recargar(self.op))
        self.assertEqual(c.post(f"/api/solicitudes/{s['id']}/enviar/", {"version": 1}, format="json").status_code, 200)

    def test_una_lider_que_pasa_a_otro_perfil_no_firma(self):
        s = self.enviada()
        self.lider.groups.set([Group.objects.get(name=OPERATIVO)])
        r = self.como(self.recargar(self.lider)).post(
            f"/api/solicitudes/{s['id']}/aprobar-revision/",
            {"version": s["version"], "firma": png_b64()},
            format="json",
        )
        self.assertEqual(r.status_code, 404)  # ya ni la ve: no es suya y su perfil no ve las de otros
