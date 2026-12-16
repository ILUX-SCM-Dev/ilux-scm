"""AUD-03: un archivo sin registros no cambia nada; archivar en masa exige confirmar el número de la vista previa.
AUD-04: el texto que empieza por = + - @ se exporta como texto, no como fórmula."""

import io

from django.test import TestCase
from openpyxl import Workbook, load_workbook
from rest_framework.test import APIClient

from auditoria.models import Registro
from cuentas.permisos import ADMIN, LIDER
from cuentas.pruebas import usuario

from .models import Grupo, Material
from .tests_panel import archivo


def xlsx(filas, encabezado=("codigo", "nombre", "grupo", "unidad")):
    wb = Workbook()
    ws = wb.active
    ws.append(list(encabezado))
    for f in filas:
        ws.append(list(f))
    b = io.BytesIO()
    wb.save(b)
    b.seek(0)
    b.name = "cat.xlsx"
    return b


class ImportadorVacioTests(TestCase):
    def setUp(self):
        self.c = APIClient()
        self.c.force_authenticate(usuario("lid", LIDER))
        g = Grupo.objects.create(nombre="CABLES")
        Material.objects.create(codigo="100", nombre="Cable 12", grupo=g, unidad="MT")
        Material.objects.create(codigo="200", nombre="Viejo", grupo=g, unidad="UNIDAD")

    def subir(self, f, **extra):
        return self.c.post("/api/catalogo/importar/", {"archivo": f, **extra}, format="multipart")

    def nada_cambio(self):
        self.assertEqual(Material.objects.filter(activo=True).count(), 2)
        self.assertFalse(Registro.objects.filter(accion=Registro.Accion.IMPORTAR).exists())

    def test_solo_encabezados_csv_no_archiva_nada(self):
        for previa in ("1", ""):
            r = self.subir(archivo([]), desactivar_faltantes="1", vista_previa=previa, confirmar_archivar="2")
            self.assertEqual(r.status_code, 400, r.content)
            self.assertEqual(r.json()["codigo"], "archivo_vacio")
        self.nada_cambio()

    def test_xlsx_vacio_y_filas_en_blanco(self):
        for f in (xlsx([]), xlsx([("", "", "", ""), (None, None, None, None)])):
            r = self.subir(f, desactivar_faltantes="1", confirmar_archivar="2")
            self.assertEqual((r.status_code, r.json()["codigo"]), (400, "archivo_vacio"))
        self.nada_cambio()

    def test_csv_de_cero_bytes(self):
        f = io.BytesIO(b"")
        f.name = "cat.csv"
        r = self.subir(f, desactivar_faltantes="1")
        self.assertEqual(r.status_code, 400)
        self.nada_cambio()

    def test_filas_en_blanco_intercaladas_se_ignoran_y_las_filas_conservan_su_numero(self):
        f = xlsx([("100", "Cable 12", "CABLES", "MT"), ("", "", "", ""), ("300", "", "CABLES", "MT")])
        d = self.subir(f, vista_previa="1").json()
        self.assertEqual(d["resumen"]["filas"], 2)
        self.assertEqual([e["fila"] for e in d["errores"]], [4])  # la fila de Excel donde está el error

    def test_archivar_en_masa_exige_confirmar_el_numero_de_la_vista_previa(self):
        f = lambda: archivo(["100,Cable 12,CABLES,MT,"])  # noqa: E731  el 200 se archivaría
        d = self.subir(f(), vista_previa="1", desactivar_faltantes="1").json()
        self.assertEqual(d["resumen"]["a_archivar"], 1)
        r = self.subir(f(), desactivar_faltantes="1")
        self.assertEqual((r.status_code, r.json()["codigo"]), (400, "confirmar_archivado"))
        r = self.subir(f(), desactivar_faltantes="1", confirmar_archivar="5")  # la base cambió desde la vista previa
        self.assertEqual(r.status_code, 400)
        self.assertTrue(Material.objects.get(codigo="200").activo)
        r = self.subir(f(), desactivar_faltantes="1", confirmar_archivar="1")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertFalse(Material.objects.get(codigo="200").activo)
        self.assertEqual(Registro.objects.filter(accion=Registro.Accion.IMPORTAR).count(), 1)

    def test_sin_archivar_no_pide_confirmacion_y_un_archivo_valido_aplica(self):
        r = self.subir(archivo(["100,Cable 12 AWG,CABLES,MT,", "300,Guantes,EPP,UNIDAD,EQUIPO"]))
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["creados"], 1)
        self.assertTrue(Material.objects.get(codigo="200").activo)

    def test_archivo_con_errores_no_aplica(self):
        r = self.subir(archivo(["100,,CABLES,MT,"]), desactivar_faltantes="1", confirmar_archivar="1")
        self.assertEqual(r.status_code, 400)
        self.nada_cambio()


class FormulasEnExcelTests(TestCase):
    PELIGROSOS = ["=1+1", "+57 300", "-5", "@SUMA(A1)", '=HYPERLINK("http://x","clic")']

    def setUp(self):
        g = Grupo.objects.create(nombre="=G")
        for i, nombre in enumerate(self.PELIGROSOS):
            Material.objects.create(codigo=f"F{i}", nombre=nombre, grupo=g, unidad="UNIDAD")

    def celdas(self, contenido):
        wb = load_workbook(io.BytesIO(contenido))
        return [c for ws in wb for fila in ws.iter_rows() for c in fila if c.value is not None]

    def test_exportacion_completa_guarda_texto_literal(self):
        c = APIClient()
        c.force_authenticate(usuario("adm", ADMIN))
        r = c.get("/api/exportar/")
        self.assertEqual(r.status_code, 200)
        celdas = self.celdas(r.content)
        self.assertFalse([c.value for c in celdas if c.data_type == "f"])  # ninguna fórmula
        textos = {c.value for c in celdas if c.data_type == "s"}
        self.assertTrue(set(self.PELIGROSOS) | {"=G"} <= textos)
        # Números, fechas y booleanos siguen siendo de su tipo
        tipos = {c.data_type for c in celdas}
        self.assertIn("b", tipos)  # booleanos (Activo, Archivado)
        self.assertIn("d", tipos)

    def test_excel_de_remisiones_tambien(self):
        from remisiones.services import excel

        wb = Workbook()
        wb.remove(wb.active)
        excel._hoja(wb, "Prueba", "Tabla1", ["Proyecto", "Cantidad"], [["=1+1", 3], ["@x", 2.5]])
        b = io.BytesIO()
        wb.save(b)
        celdas = self.celdas(b.getvalue())
        self.assertEqual(
            [(c.value, c.data_type) for c in celdas[2:]], [("=1+1", "s"), (3, "n"), ("@x", "s"), (2.5, "n")]
        )

    def test_marcar_texto_no_toca_numeros_fechas_ni_booleanos(self):
        from datetime import date

        from reportes.excel_seguro import agregar_fila

        wb = Workbook()
        ws = wb.active
        agregar_fila(ws, [1, 2.5, True, None, date(2027, 1, 2), "=x", "normal"])
        self.assertEqual([c.data_type for c in ws[1]], ["n", "n", "b", "n", "d", "s", "s"])
