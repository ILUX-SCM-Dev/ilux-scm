"""AUD-138: «Exportar todos los datos» trae las solicitudes, sus elementos y qué cambió. Datos sintéticos."""

from io import BytesIO

from django.db import connection
from django.test.utils import CaptureQueriesContext
from openpyxl import load_workbook
from rest_framework.test import APITestCase

from cuentas.permisos import ADMIN
from cuentas.pruebas import usuario
from recepcion.tests import Base
from solicitudes.models import ActividadSolicitud, Solicitud


class ExportarTests(Base, APITestCase):
    def setUp(self):
        super().setUp()
        self.admin = usuario("adm-exp", ADMIN)
        self.sol = Solicitud.objects.get(pk=self.autorizada()["id"])

    def libro(self):
        r = self.como(self.admin).get("/api/exportar/")
        self.assertEqual(r.status_code, 200)
        return load_workbook(BytesIO(r.content))

    def filas(self, wb, hoja):
        encabezado, *filas = wb[hoja].iter_rows(values_only=True)
        return [dict(zip(encabezado, f, strict=True)) for f in filas]

    def test_trae_las_solicitudes_y_sus_elementos(self):
        ActividadSolicitud.objects.create(solicitud=self.sol, orden=9, descripcion="Tender la línea")
        wb = self.libro()
        fila = next(f for f in self.filas(wb, "Solicitudes") if f["Número"] == self.sol.numero)
        self.assertEqual((fila["ID"], fila["Estado"]), (str(self.sol.pk), "Autorizada para almacén"))
        self.assertEqual((fila["Proyecto"], fila["Cliente"]), (self.sol.proyecto.nombre, self.sol.cliente.nombre))
        self.assertIn("Tender la línea", fila["Actividades"])
        firma = self.sol.autorizaciones.first()
        self.assertIn(f"{firma.get_tipo_display()}: {firma.firmante}", fila["Firmas"])
        elementos = [f for f in self.filas(wb, "Ítems de solicitud") if f["ID solicitud"] == str(self.sol.pk)]
        self.assertEqual(
            [(f["Código"], f["Cantidad"]) for f in elementos],
            [(e.material.codigo, float(e.cantidad)) for e in self.sol.elementos.select_related("material")],
        )

    def test_los_borradores_no_salen_ni_en_la_bitacora_y_las_firmas_tampoco(self):
        r = self.como(self.op).post(
            "/api/solicitudes/", {"observaciones": "SECRETO DEL BORRADOR", "elementos": []}, format="json"
        )
        self.assertEqual(r.status_code, 201, r.content)
        wb = self.libro()
        texto = " ".join(str(c.value) for ws in wb for fila in ws.iter_rows() for c in fila if c.value is not None)
        self.assertNotIn("SECRETO DEL BORRADOR", texto)
        self.assertNotIn(r.json()["id"], [f["ID"] for f in self.filas(wb, "Solicitudes")])
        self.assertIn("(borrador: solo lo ve quien lo escribe)", [f["Qué cambió"] for f in self.filas(wb, "Bitácora")])
        self.assertNotIn("sha256", texto)
        self.assertNotIn(self.sol.autorizaciones.first().sha256, texto)

    def test_la_bitacora_dice_que_cambio(self):
        cuerpo = {"nombre": "Cable nuevo", "tipo": "EQUIPO"}
        self.como(self.lider).patch(f"/api/materiales/{self.cable.pk}/", cuerpo, format="json")
        ultima = self.filas(self.libro(), "Bitácora")[-1]
        self.assertEqual(ultima["Acción"], "Modificó")
        self.assertIn(f"nombre: {self.cable.nombre} → CABLE NUEVO", ultima["Qué cambió"])
        self.assertIn("tipo: MATERIAL → EQUIPO", ultima["Qué cambió"])

    def test_mas_solicitudes_no_hacen_mas_consultas(self):
        with CaptureQueriesContext(connection) as una:
            self.libro()
        for _ in range(3):
            self.autorizada()
        with CaptureQueriesContext(connection) as cuatro:
            self.libro()
        self.assertEqual(len(cuatro), len(una))
