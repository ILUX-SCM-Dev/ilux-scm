"""Revisión de la líder (#34) y autorización con firma (#35): historial de cambios con antes y después."""

import re
import shutil
import tempfile
import uuid
from unittest.mock import patch

from django.test import override_settings
from rest_framework.test import APIClient, APITestCase

from catalogo.models import Grupo, Material
from cuentas.permisos import ADMIN, ALMACEN, DIRECTOR, LIDER, OPERATIVO
from cuentas.pruebas import usuario
from proyectos.pruebas import proyecto
from remisiones.services.pdf import _fecha
from remisiones.tests import png_b64
from remisiones.tests_documentos import textos_del_pdf

from . import documentos
from .models import Solicitud

TMP = tempfile.mkdtemp(prefix="scm-rev-")


@override_settings(MEDIA_ROOT=TMP)
class Base(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.op = usuario("op", OPERATIVO)
        cls.lider = usuario("lider", LIDER, first_name="Laura")
        cls.dir = usuario("dir", DIRECTOR)
        cls.admin = usuario("adm", ADMIN)
        cls.alm = usuario("alm", ALMACEN)
        g = Grupo.objects.create(nombre="G")
        cls.cable = Material.objects.create(codigo="100", nombre="Cable", grupo=g, unidad="MT")
        cls.p = proyecto("Obra")

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TMP, ignore_errors=True)

    def como(self, u):
        c = APIClient()
        c.force_authenticate(u)
        return c

    def enviada(self, **kw):
        c = self.como(self.op)
        sid = str(uuid.uuid4())
        c.post(
            "/api/solicitudes/",
            {
                "id": sid,
                "proyecto": self.p.id,
                "fecha_requerida": "2030-01-10",
                "elementos": [{"material": self.cable.id, "cantidad": "3"}],
                **kw,
            },
            format="json",
        )
        return c.post(f"/api/solicitudes/{sid}/enviar/", {"version": 1}, format="json").json()


@override_settings(MEDIA_ROOT=TMP)
class RevisionTests(Base):
    def test_historial_con_antes_y_despues_de_lo_que_cambio_la_lider(self):
        s = self.enviada()
        r = self.como(self.lider).patch(
            f"/api/solicitudes/{s['id']}/",
            {"version": s["version"], "elementos": [{"material": self.cable.id, "cantidad": "5"}], "tecnicos": 2},
            format="json",
        )
        self.assertEqual(r.status_code, 200, r.content)
        h = self.como(self.lider).get(f"/api/solicitudes/{s['id']}/historial/").json()
        self.assertEqual([x["accion"] for x in h], ["CREAR", "CAMBIAR_ESTADO", "MODIFICAR"])
        cambio = h[-1]
        self.assertEqual(cambio["usuario_nombre"], "Laura")
        self.assertEqual(cambio["cambios"]["elementos"], [["100 × 3"], ["100 × 5"]])
        self.assertEqual(cambio["cambios"]["tecnicos"], [None, 2])
        self.assertNotIn("ip", cambio)

    def test_historial_solo_para_quien_ve_la_bitacora(self):
        s = self.enviada()
        for u, codigo in ((self.lider, 200), (self.dir, 200), (self.admin, 200), (self.op, 404), (self.alm, 404)):
            self.assertEqual(self.como(u).get(f"/api/solicitudes/{s['id']}/historial/").status_code, codigo, u.username)

    def test_la_firma_del_director_la_ven_lider_director_y_admin(self):
        s = self.enviada()
        lid = self.como(self.lider)
        lid.post(f"/api/solicitudes/{s['id']}/aprobar-revision/", {"version": s["version"]}, format="json")
        v = lid.get(f"/api/solicitudes/{s['id']}/").json()["version"]
        r = self.como(self.dir).post(
            f"/api/solicitudes/{s['id']}/firmar/", {"version": v, "firma": png_b64()}, format="json"
        )
        self.assertEqual(r.json()["estado"], "AUTORIZADA")
        url = r.json()["autorizaciones"][0]["firma_url"]
        for u in (self.lider, self.dir, self.admin):
            resp = self.como(u).get(url)
            self.assertEqual((resp.status_code, resp["Content-Type"]), (200, "image/png"))
        # El operativo ve que está autorizada y por quién, pero no la imagen (D1)
        d = self.como(self.op).get(f"/api/solicitudes/{s['id']}/").json()
        self.assertEqual(d["autorizaciones"][0]["tipo"], DIRECTOR)
        self.assertNotIn("firma_url", d["autorizaciones"][0])
        self.assertEqual(self.como(self.op).get(url).status_code, 404)


@override_settings(MEDIA_ROOT=TMP)
class CancelarYDocumentosTests(Base):
    """#36 (cancelar con motivo, D7) y #37 (PDF y Excel de la solicitud, §11, D25)."""

    def autorizada(self, **kw):
        s = self.enviada(numero_cotizacion_interna="77", **kw)
        lid = self.como(self.lider)
        lid.post(
            f"/api/solicitudes/{s['id']}/aprobar-revision/",
            {"version": s["version"], "firma": png_b64()},
            format="json",
        )
        return lid.get(f"/api/solicitudes/{s['id']}/").json()

    # ------------------------------------------------------------ #36

    def test_cancelada_sigue_visible_y_su_numero_no_se_reutiliza(self):
        s = self.enviada()
        r = self.como(self.lider).post(
            f"/api/solicitudes/{s['id']}/cancelar/",
            {"motivo": "El cliente canceló", "version": s["version"]},
            format="json",
        )
        self.assertEqual(r.json()["estado"], "CANCELADA")
        mias = self.como(self.op).get("/api/solicitudes/?mias=1").json()
        mias = mias.get("results", mias)
        self.assertIn(s["id"], [x["id"] for x in mias])
        otra = self.enviada()
        self.assertNotEqual(otra["numero"], s["numero"])
        self.assertGreater(otra["numero"], s["numero"])
        h = self.como(self.lider).get(f"/api/solicitudes/{s['id']}/historial/").json()
        self.assertEqual(h[-1]["detalle"], "El cliente canceló")

    def test_cancelar_sin_motivo_o_con_version_vieja_no_cambia_nada(self):
        s = self.enviada()
        c = self.como(self.lider)
        self.assertEqual(
            c.post(
                f"/api/solicitudes/{s['id']}/cancelar/", {"motivo": "  ", "version": s["version"]}, format="json"
            ).status_code,
            400,
        )
        self.assertEqual(
            c.post(f"/api/solicitudes/{s['id']}/cancelar/", {"motivo": "x", "version": 1}, format="json").status_code,
            409,
        )
        self.assertEqual(c.get(f"/api/solicitudes/{s['id']}/").json()["estado"], "EN_REVISION")

    def test_los_textos_tienen_el_mismo_limite_que_la_pantalla(self):
        """AUD-130: sin límite, un texto enorme tumbaba el PDF de la solicitud."""
        s = self.enviada()
        c = self.como(self.lider)
        for ruta, campo, maximo in (
            ("cancelar", "motivo", 2000),
            ("devolver", "comentario", 2000),
            ("aprobacion-cliente", "nota", 500),
        ):
            datos = {campo: "x" * (maximo + 1), "version": s["version"]}
            r = c.post(f"/api/solicitudes/{s['id']}/{ruta}/", datos, format="json")
            self.assertEqual(r.status_code, 400, ruta)
            self.assertIn(campo, r.json()["errores"], ruta)
        self.assertEqual(c.get(f"/api/solicitudes/{s['id']}/").json()["estado"], "EN_REVISION")
        r = c.post(
            f"/api/solicitudes/{s['id']}/devolver/", {"comentario": "x" * 2000, "version": s["version"]}, format="json"
        )
        self.assertEqual(r.status_code, 200, r.content)

    # ------------------------------------------------------------ #37

    def test_pdf_y_excel_para_quien_ve_la_solicitud(self):
        s = self.autorizada()
        for u in (self.op, self.lider, self.dir, self.admin, self.alm):
            r = self.como(u).get(f"/api/solicitudes/{s['id']}/pdf/")
            self.assertEqual(r.status_code, 200, u.username)
            self.assertTrue(r.content.startswith(b"%PDF"))
            self.assertIn(f"Solicitud_{s['numero']}.pdf", r["Content-Disposition"])
        otro = usuario("op2", OPERATIVO)
        self.assertEqual(self.como(otro).get(f"/api/solicitudes/{s['id']}/pdf/").status_code, 404)
        self.assertEqual(self.como(otro).get(f"/api/solicitudes/{s['id']}/excel/").status_code, 404)
        # AUD-77: la pantalla mostraba «No Solicitud matches the given query.»
        r = self.como(otro).get(f"/api/solicitudes/{s['id']}/")
        self.assertEqual((r.status_code, r.json()["detail"]), (404, "No lo encontramos, o tu perfil no puede verlo."))

    def test_la_imagen_de_la_firma_solo_va_en_el_pdf_de_quien_la_puede_ver(self):
        s = self.autorizada()
        con = self.como(self.lider).get(f"/api/solicitudes/{s['id']}/pdf/").content
        sin = self.como(self.op).get(f"/api/solicitudes/{s['id']}/pdf/").content
        self.assertIn(b"/Subtype /Image", con)
        self.assertNotIn(b"/Subtype /Image", sin)

    # ------------------------------------------------------------ AUD-116

    def pdf(self, sol, ver_firmas):
        """(hojas, textos) del PDF."""
        with patch.object(documentos, "Paragraph", wraps=documentos.Paragraph) as p:
            contenido = documentos.generar_pdf(sol, ver_firmas)
        return len(re.findall(rb"/Type /Page\b", contenido)), [c.args[0] for c in p.call_args_list]

    def con_elementos(self, n):
        ms = Material.objects.bulk_create(
            Material(codigo=f"P{i}", nombre=f"Material de prueba número {i}", grupo=self.cable.grupo, unidad="MT")
            for i in range(n)
        )
        s = self.autorizada(
            elementos=[{"material": m.id, "cantidad": "2"} for m in ms],
            numero_servicio=15943,
            observaciones="Entregar en la portería antes de las 8:00 a. m.",
            actividades=["Tender el cable de los circuitos 1 a 4", "Montar el tablero y rotular los circuitos"],
        )
        return Solicitud.objects.get(pk=s["id"])

    def test_quien_no_ve_la_firma_lee_que_si_esta_autorizada(self):
        sol = self.con_elementos(1)
        a = sol.autorizaciones.get()
        _, oculta = self.pdf(sol, False)
        dice = f"<b>Autorizada con firma en el SCM</b> por {a.firmante}, {a.get_tipo_display()}, el {_fecha(a.fecha)}."
        self.assertIn(dice, oculta)
        self.assertTrue(any("La imagen de la firma no sale en esta copia" in t for t in oculta))
        _, visible = self.pdf(sol, True)
        self.assertNotIn(dice, visible)

    def test_una_solicitud_corta_cabe_en_una_hoja(self):
        sol = self.con_elementos(3)
        self.assertEqual([self.pdf(sol, ver)[0] for ver in (True, False)], [1, 1])

    def test_el_numero_de_servicio_lleva_puntos_y_va_en_rojo(self):
        from io import BytesIO

        from openpyxl import load_workbook

        sol = self.con_elementos(1)
        _, textos = self.pdf(sol, True)
        self.assertTrue(any("15.943" in t and "0xa11d13" in t for t in textos), textos)
        self.assertIn("Datos como estaban al momento de la firma.", textos)
        libros = (f"/api/solicitudes/{sol.pk}/excel/", "Solicitud"), ("/api/reportes/consolidado/", "Solicitudes")
        for ruta, hoja in libros:
            with self.subTest(hoja=hoja):
                ws = load_workbook(BytesIO(self.como(self.lider).get(ruta).content))[hoja]
                c = next(c for fila in ws.iter_rows(min_row=2) for c in fila if c.value == 15943)
                self.assertEqual((c.number_format, c.font.color.rgb), ("#,##0", "00A11D13"))

    def test_una_cancelada_sin_firma_no_dice_que_puede_cambiar(self):
        # AUD-76: decía «puede cambiar» y «Sin firma de autorización todavía»
        s = self.enviada()
        r = self.como(self.lider).post(
            f"/api/solicitudes/{s['id']}/cancelar/", {"motivo": "Se aplazó", "version": s["version"]}, format="json"
        )
        self.assertEqual(r.status_code, 200)
        textos = " ".join(textos_del_pdf(documentos, Solicitud.objects.get(pk=s["id"]), True))
        self.assertIn("Se canceló sin firma de autorización", textos)
        self.assertIn("Se canceló antes de firmarse.", textos)
        self.assertNotIn("todavía", textos)

    def test_sin_numero_oficial_no_hay_documento(self):
        c = self.como(self.op)
        sid = str(uuid.uuid4())
        c.post("/api/solicitudes/", {"id": sid, "proyecto": self.p.id}, format="json")
        r = c.get(f"/api/solicitudes/{sid}/pdf/")
        self.assertEqual((r.status_code, r.json()["codigo"]), (409, "sin_numero"))
        self.assertEqual(c.get(f"/api/solicitudes/{sid}/excel/").status_code, 409)

    def test_excel_con_datos_y_elementos(self):
        from io import BytesIO

        from openpyxl import load_workbook

        s = self.autorizada()
        r = self.como(self.lider).get(f"/api/solicitudes/{s['id']}/excel/")
        wb = load_workbook(BytesIO(r.content))
        self.assertEqual(wb.sheetnames, ["Solicitud", "Elementos"])
        datos = {a: b for a, b in wb["Solicitud"].iter_rows(min_row=2, values_only=True)}
        self.assertEqual(datos["Número"], s["numero"])
        self.assertEqual(datos["Estado"], "Autorizada para almacén")
        self.assertEqual(datos["Cotización interna"], "77")
        self.assertIn("Laura", datos["Autorizada por"])
        filas = list(wb["Elementos"].iter_rows(min_row=2, values_only=True))
        self.assertEqual(filas, [(1, "100", "Cable", filas[0][3], 3.0, None)])

    def test_el_formato_sale_de_la_configuracion(self):
        from datetime import date

        from configuracion.models import Empresa
        from remisiones.services.pdf import _formato

        e = Empresa.actual()
        e.formato_solicitud_codigo, e.formato_solicitud_version = "XX-S-01", "02"
        e.formato_solicitud_vigencia = date(2026, 1, 15)
        e.save()
        self.assertEqual(_formato(e, "solicitud"), "Código XX-S-01 · Versión 02 · Vigencia 15/01/2026")
        self.assertEqual(_formato(e), "")  # el de la remisión es aparte
        r = self.como(self.admin).get("/api/configuracion/").json()
        self.assertEqual(r["formato_solicitud_codigo"], "XX-S-01")
