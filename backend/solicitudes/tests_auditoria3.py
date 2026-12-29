"""Auditoría 3 (cierre de la etapa 2): AUD-16, AUD-22, AUD-23 y AUD-24 con PostgreSQL real."""

import shutil
import tempfile
import threading
import uuid
from base64 import b64encode
from decimal import Decimal
from io import BytesIO
from unittest import mock

from django.db import transaction
from django.test import TransactionTestCase, override_settings
from openpyxl import load_workbook
from PIL import Image
from rest_framework.test import APIClient, APITestCase

from catalogo.models import Grupo, Material
from configuracion.models import Empresa
from cuentas.permisos import ADMIN, ALMACEN, DIRECTOR, LIDER, OPERATIVO
from cuentas.pruebas import usuario
from proyectos.pruebas import proyecto
from proyectos.tests_concurrencia import en_hilos
from remisiones.tests import png_b64

from . import servicios
from .models import Autorizacion, Solicitud

TMP = tempfile.mkdtemp(prefix="scm-aud3-")
E = Solicitud.Estado


def png(ancho, alto):
    buf = BytesIO()
    Image.new("RGBA", (ancho, alto), (0, 0, 0, 0)).save(buf, "PNG")
    return "data:image/png;base64," + b64encode(buf.getvalue()).decode()


class Base:
    def preparar(self):
        self.op = usuario("op", OPERATIVO)
        self.lider = usuario("lider", LIDER, first_name="Laura")
        self.dir = usuario("dir", DIRECTOR)
        self.admin = usuario("adm", ADMIN)
        self.alm = usuario("alm", ALMACEN)
        self.g = Grupo.objects.create(nombre="G")
        self.cable = Material.objects.create(codigo="100", nombre="Cable", grupo=self.g, unidad="MT")
        self.p = proyecto("Obra")

    def como(self, u):
        c = APIClient()
        c.force_authenticate(u)
        return c

    def enviada(self, elementos=None, **kw):
        c = self.como(self.op)
        sid = str(uuid.uuid4())
        r = c.post(
            "/api/solicitudes/",
            {
                "id": sid,
                "proyecto": self.p.id,
                "fecha_requerida": "2030-01-10",
                "elementos": elementos or [{"material": self.cable.id, "cantidad": "3"}],
                **kw,
            },
            format="json",
        )
        assert r.status_code == 201, r.content
        return c.post(f"/api/solicitudes/{sid}/enviar/", {"version": 1}, format="json").json()

    def autorizar(self, s, firma=None):
        r = self.como(self.lider).post(
            f"/api/solicitudes/{s['id']}/aprobar-revision/",
            {"version": s["version"], "firma": firma or png_b64()},
            format="json",
        )
        assert r.status_code == 200, r.content
        return r.json()


@override_settings(MEDIA_ROOT=TMP)
class IntegridadDocumentosTests(Base, APITestCase):
    """AUD-16: el documento de una solicitud firmada no cambia si después cambian el catálogo o el proyecto."""

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TMP, ignore_errors=True)

    def setUp(self):
        self.preparar()

    def excel(self, u, sid):
        wb = load_workbook(BytesIO(self.como(u).get(f"/api/solicitudes/{sid}/excel/").content))
        datos = dict(wb["Solicitud"].iter_rows(min_row=2, values_only=True))
        filas = list(wb["Elementos"].iter_rows(min_row=2, values_only=True))
        return datos, filas

    def test_cambiar_catalogo_y_proyecto_despues_de_firmar_no_cambia_el_documento(self):
        s = self.enviada()
        # La líder modifica en la revisión: lo firmado es lo revisado, no lo enviado
        r = self.como(self.lider).patch(
            f"/api/solicitudes/{s['id']}/",
            {"version": s["version"], "elementos": [{"material": self.cable.id, "cantidad": "5.5"}]},
            format="json",
        )
        s = self.autorizar(r.json())
        antes = self.excel(self.lider, s["id"])
        # Después de firmar cambian el material y el proyecto
        Material.objects.filter(pk=self.cable.pk).update(nombre="Cable renombrado", codigo="999")
        self.p.nombre = "Obra renombrada"
        self.p.save()
        despues = self.excel(self.lider, s["id"])
        self.assertEqual(antes, despues)
        datos, filas = despues
        self.assertEqual(filas[0][1:5], ("100", "Cable", filas[0][3], 5.5))
        self.assertEqual(datos["Proyecto"], "Obra")
        self.assertEqual(datos["Origen de los datos"], "Datos como estaban al momento de la firma.")
        # El original enviado sigue aparte (3), no se confunde con lo firmado (5,5)
        sol = Solicitud.objects.get(pk=s["id"])
        self.assertEqual(sol.original["elementos"][0]["cantidad"], "3.00")
        a = sol.autorizaciones.get()
        self.assertEqual(a.contenido["elementos"][0]["cantidad"], "5.50")
        self.assertEqual(a.contenido_sha256, servicios.huella(a.contenido))
        self.assertEqual(a.version_firmada, r.json()["version"])

    def test_una_firma_anterior_sin_contenido_dice_que_usa_los_datos_actuales(self):
        s = self.autorizar(self.enviada())
        Autorizacion.objects.filter(solicitud_id=s["id"]).update(contenido=None, contenido_sha256="")
        Material.objects.filter(pk=self.cable.pk).update(nombre="Cable nuevo")
        datos, filas = self.excel(self.lider, s["id"])
        self.assertIn("datos actuales", datos["Origen de los datos"])
        self.assertEqual(filas[0][2], "Cable nuevo")  # no se inventa el pasado: se dice que es lo actual

    def test_sin_firma_el_documento_avisa_que_puede_cambiar(self):
        s = self.enviada()
        datos, _ = self.excel(self.lider, s["id"])
        self.assertIn("puede cambiar", datos["Origen de los datos"])

    def test_la_firma_queda_en_la_bitacora_con_la_huella_del_contenido(self):
        s = self.autorizar(self.enviada())
        h = self.como(self.lider).get(f"/api/solicitudes/{s['id']}/historial/").json()
        firma = next(x for x in h if x["accion"] == "FIRMAR")
        a = Autorizacion.objects.get(solicitud_id=s["id"])
        self.assertEqual(firma["cambios"]["contenido_sha256"], a.contenido_sha256)


@override_settings(MEDIA_ROOT=TMP)
class RobustezDocumentosTests(Base, APITestCase):
    """AUD-24: tamaños, textos largos, Unicode, decimales, fórmulas, firmas de varias medidas, multipágina."""

    def setUp(self):
        self.preparar()

    def materiales(self, n):
        ms = [
            Material(
                codigo=f"C{i:04d}",
                nombre=('=HYPERLINK("http://x") ' if i == 0 else "")
                + f"Material {i} — Ñandú «ç» 电缆 "
                + "x" * (i % 3 * 60),
                grupo=self.g,
                unidad="MT",
            )
            for i in range(n)
        ]
        Material.objects.bulk_create(ms)
        return list(Material.objects.filter(codigo__startswith="C").order_by("codigo"))

    def test_1_50_100_y_200_elementos_con_textos_largos_unicode_y_decimales(self):
        mats = self.materiales(200)
        largo = ("Observación muy larga con saltos\nde línea, <etiquetas> & símbolos 😀 " * 30)[:1900]
        for n in (1, 50, 100, 200):
            elementos = [
                {
                    "material": m.id,
                    "cantidad": "1234567.89" if i % 2 else "0.01",
                    "observacion": "=1+1" if i == 0 else "",
                }
                for i, m in enumerate(mats[:n])
            ]
            s = self.enviada(elementos=elementos, observaciones=largo, actividades=["=CMD()", "Tender " * 200])
            s = self.autorizar(s, firma=png(1600, 300) if n % 2 else png(40, 400))
            for u in (self.lider, self.op):
                r = self.como(u).get(f"/api/solicitudes/{s['id']}/pdf/")
                self.assertEqual(r.status_code, 200, (n, u.username))
                self.assertTrue(r.content.startswith(b"%PDF"))
                paginas = r.content.count(b"/Type /Page\n") + r.content.count(b"/Type /Page ")
                if n >= 100:
                    self.assertGreater(paginas, 1, n)
            datos, filas = IntegridadDocumentosTests.excel(self, self.lider, s["id"])
            self.assertEqual(len(filas), n)
            self.assertEqual(sum(1 for f in filas if f[4] == Decimal("1234567.89") or f[4] == 1234567.89), n // 2)
            # Nada se vuelve fórmula (AUD-04)
            wb = load_workbook(BytesIO(self.como(self.lider).get(f"/api/solicitudes/{s['id']}/excel/").content))
            for ws in wb:
                for fila in ws.iter_rows():
                    for c in fila:
                        self.assertNotEqual(c.data_type, "f", (ws.title, c.coordinate, c.value))
            self.assertTrue(filas[0][2].startswith("=HYPERLINK"))

    def test_cancelada_lleva_motivo_y_configuraciones_distintas(self):
        e = Empresa.actual()
        e.nombre, e.color_principal = "Otra Empresa Con Un Nombre Bastante Largo S.A.S.", "#88CCEE"
        e.formato_solicitud_codigo, e.formato_solicitud_version = "ZZ-01", "7"
        e.save()
        s = self.enviada()
        self.como(self.lider).post(
            f"/api/solicitudes/{s['id']}/cancelar/", {"motivo": "Motivo con «Unicode» & <b>", "version": s["version"]}
        )
        r = self.como(self.op).get(f"/api/solicitudes/{s['id']}/pdf/")
        self.assertEqual(r.status_code, 200)
        datos, _ = IntegridadDocumentosTests.excel(self, self.lider, s["id"])
        self.assertEqual(datos["Motivo de cancelación"], "Motivo con «Unicode» & <b>")
        self.assertEqual(datos["Estado"], "Cancelada")


class FirmaAlMismoTiempoQueOtroCambioTests(Base, TransactionTestCase):
    """AUD-15 (servidor): firmar con la versión vista y otra edición a la vez: gana una, la otra recibe 409."""

    def test_editar_y_aprobar_con_firma_a_la_vez(self):
        self.preparar()
        s = self.enviada()

        def editar():
            return (
                self.como(self.lider)
                .patch(f"/api/solicitudes/{s['id']}/", {"version": s["version"], "tecnicos": 9}, format="json")
                .status_code
            )

        def firmar():
            return (
                self.como(self.lider)
                .post(
                    f"/api/solicitudes/{s['id']}/aprobar-revision/",
                    {"version": s["version"], "firma": png_b64()},
                    format="json",
                )
                .status_code
            )

        codigos = en_hilos(editar, firmar)
        self.assertEqual(sorted(codigos), [200, 409])
        sol = Solicitud.objects.get(pk=s["id"])
        if sol.autorizaciones.exists():
            # Si ganó la firma, lo firmado es exactamente la versión que vio (sin los 9 técnicos)
            a = sol.autorizaciones.get()
            self.assertEqual((a.version_firmada, a.contenido["tecnicos"], sol.tecnicos), (s["version"], None, None))
        else:
            self.assertEqual(sol.tecnicos, 9)


class CancelarContraPrimeraRemisionTests(Base, TransactionTestCase):
    """AUD-23: cancelar y crear la primera remisión a la vez. El bloqueo de la fila las ordena: nunca quedan las
    dos (una solicitud cancelada con despacho, o una remisión de una cancelada)."""

    def test_cancelar_e_iniciar_despacho_a_la_vez(self):
        self.preparar()
        s = self.autorizar(self.enviada())
        barrera = threading.Barrier(2, timeout=10)
        original = servicios._bloquear

        def bloquear_a_la_vez(sol):
            barrera.wait()  # las dos llegan al bloqueo al mismo tiempo
            return original(sol)

        def cancelar():
            try:
                with transaction.atomic():
                    servicios.cancelar(self.lider, Solicitud(pk=s["id"]), "Cliente canceló", version=s["version"])
                return "cancelada"
            except Exception as e:  # noqa: BLE001
                return type(e).__name__

        def despachar():
            try:
                with transaction.atomic():
                    servicios.iniciar_despacho(Solicitud(pk=s["id"]), self.alm)
                return "despacho"
            except Exception as e:  # noqa: BLE001
                return type(e).__name__

        with mock.patch.object(servicios, "_bloquear", bloquear_a_la_vez):
            r = en_hilos(cancelar, despachar)
        estado = Solicitud.objects.get(pk=s["id"]).estado
        self.assertIn(estado, (E.CANCELADA, E.EN_PROCESO_DESPACHO))
        if estado == E.CANCELADA:
            self.assertEqual(r, ["cancelada", "EstadoInvalido"])
        else:
            # Ganó el despacho: la cancelación llega con versión vieja o en un estado que ya no se cancela
            self.assertEqual(r[1], "despacho")
            self.assertIn(r[0], ("EstadoInvalido", "Conflicto"))

    def test_transiciones_de_etapa_3_ya_implementadas(self):
        self.preparar()
        s = self.autorizar(self.enviada())
        sol = Solicitud.objects.get(pk=s["id"])
        with self.assertRaises(servicios.EstadoInvalido):
            servicios.marcar_remisionada(sol)  # sin despacho no se cierra
        servicios.iniciar_despacho(sol)
        servicios.iniciar_despacho(sol)  # repetir no hace nada
        sol.refresh_from_db()
        self.assertEqual(sol.estado, E.EN_PROCESO_DESPACHO)
        self.assertEqual(servicios.acciones(self.lider, sol), [])  # ya no se cancela (Q3)
        servicios.marcar_remisionada(sol)
        sol.refresh_from_db()
        self.assertEqual(sol.estado, E.REMISIONADA)
        for fn in (lambda: servicios.iniciar_despacho(sol), lambda: servicios.marcar_remisionada(sol)):
            with self.assertRaises(servicios.EstadoInvalido):
                fn()


class EdicionAvisaTests(Base, APITestCase):
    """AUD-15: modificar en la revisión publica `solicitud.cambio` para que las otras pantallas abiertas se enteren."""

    def setUp(self):
        self.preparar()

    def test_editar_en_revision_avisa_y_un_borrador_no(self):
        s = self.enviada()
        with mock.patch("solicitudes.servicios.publicar") as pub:
            self.como(self.lider).patch(
                f"/api/solicitudes/{s['id']}/", {"version": s["version"], "tecnicos": 2}, format="json"
            )
        self.assertEqual([c.args[0] for c in pub.call_args_list], ["solicitud.cambio"])
        c = self.como(self.op)
        b = c.post("/api/solicitudes/", {"proyecto": self.p.id}, format="json").json()
        with mock.patch("solicitudes.servicios.publicar") as pub:
            c.patch(f"/api/solicitudes/{b['id']}/", {"version": 1, "observaciones": "x"}, format="json")
        pub.assert_not_called()
