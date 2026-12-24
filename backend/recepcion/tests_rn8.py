"""#157 (RN8, D7): la firma de recepción solo vale para la versión que se firmó. Datos sintéticos."""

from io import BytesIO

from openpyxl import load_workbook
from rest_framework.test import APITestCase

from .tests import Base


def imagenes(pdf):
    return pdf.count(b"/Subtype /Image")


class FirmaDeOtraVersionTests(Base, APITestCase):
    def modificar(self, d, cantidad="3"):
        g = self.como(self.alm).get(f"/api/despachos/{d['id']}/").json()
        r = self.como(self.alm).post(
            f"/api/despachos/{d['id']}/modificar/",
            {
                "version": g["version"],
                "motivo": "Corrección",
                "elementos": [{"material": self.cable.id, "cantidad": cantidad}],
            },
            format="json",
        )
        self.assertEqual(r.status_code, 200, r.content)
        return r.json()

    def documentos(self, d):
        detalle = self.como(self.alm).get(f"/api/despachos/{d['id']}/").json()
        pdf = self.como(self.alm).get(f"/api/despachos/{d['id']}/pdf/").content
        wb = load_workbook(BytesIO(self.como(self.alm).get(f"/api/despachos/{d['id']}/excel/").content))
        datos = dict(wb["Remision"].iter_rows(min_row=2, values_only=True))
        return detalle, pdf, datos

    def test_recibida_y_modificada_la_version_nueva_no_muestra_la_firma_y_remite_a_la_firmada(self):
        _, d = self.despachada()
        self.assertEqual(self.recibir(self.escanear(d).json())[0].status_code, 201)
        self.modificar(d)
        detalle, pdf, datos = self.documentos(d)
        rec = detalle["recepcion"]
        self.assertEqual((detalle["version_vigente"], rec["version"], rec["firmo_esta_version"]), (2, 1, False))
        self.assertIn("Esta versión (2) no tiene firma de recepción", rec["aviso"])
        self.assertIn("Ana Ruiz", rec["aviso"])
        self.assertTrue(rec["aviso"].endswith("corresponde a la versión 1. Su soporte de recepción tiene la firma."))
        self.assertEqual(imagenes(pdf), 0)  # antes salía la firma de la versión 1
        self.assertEqual(datos["Recepción"], rec["aviso"])
        self.assertNotIn("Recibido por", datos)

    def test_firmada_sin_senal_sobre_una_version_vieja_tampoco_pasa_a_la_vigente(self):
        _, d = self.despachada()
        q = self.escanear(d).json()  # el celular guardó la versión 1
        self.modificar(d)  # mientras tanto almacén sacó la 2
        res, _ = self.recibir(q, version=1)
        self.assertEqual(res.status_code, 201, res.content)
        detalle, pdf, datos = self.documentos(d)
        self.assertTrue(detalle["recepcion"]["version_desactualizada"])
        self.assertFalse(detalle["recepcion"]["firmo_esta_version"])
        self.assertEqual(imagenes(pdf), 0)
        self.assertIn("corresponde a la versión 1", datos["Recepción"])

    def test_si_la_firma_es_de_la_vigente_todo_sigue_igual(self):
        _, d = self.despachada()
        self.recibir(self.escanear(d).json())
        detalle, pdf, datos = self.documentos(d)
        self.assertEqual((detalle["recepcion"]["firmo_esta_version"], detalle["recepcion"]["aviso"]), (True, ""))
        self.assertEqual(imagenes(pdf), 1)
        self.assertTrue(datos["Recibido por"].startswith("Ana Ruiz"))
        self.assertNotIn("Recepción", datos)
