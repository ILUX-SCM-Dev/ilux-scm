"""AUD-65: lo que se lista o se exporta no trae de la base los PDF guardados (unos 50 KB por fila)."""

from io import BytesIO

from django.db import connection
from django.test.utils import CaptureQueriesContext
from openpyxl import load_workbook
from rest_framework.test import APITestCase

from recepcion.tests import Base


class SinBinariosTests(Base, APITestCase):
    def setUp(self):
        super().setUp()
        _, self.d = self.despachada()
        res, _ = self.recibir(self.escanear(self.d).json())
        self.assertEqual(res.status_code, 201, res.content)

    def pedir(self, u, ruta):
        with CaptureQueriesContext(connection) as c:
            r = self.como(u).get(ruta)
        self.assertEqual(r.status_code, 200, r.content[:300])
        self.assertEqual([q["sql"][:200] for q in c if "pdf_oficial" in q["sql"] or '"png"' in q["sql"]], [], ruta)
        return r

    def test_la_exportacion_completa(self):
        wb = load_workbook(BytesIO(self.pedir(self.admin, "/api/exportar/").content))
        rem = list(wb["Remisiones"].iter_rows(min_row=2, values_only=True))
        self.assertEqual(
            [(f[1], f[9], f[11], f[13]) for f in rem], [(self.d["numero_texto"], "Luis", "Ana Ruiz", False)]
        )
        items = list(wb["Ítems de remisión"].iter_rows(min_row=2, values_only=True))
        self.assertEqual([(f[2], f[3], f[6], f[8]) for f in items], [(1, "100", 5.25, 5.25), (1, "200", 2, 2)])

    def test_la_lista_de_remisiones(self):
        fila = self.pedir(self.alm, "/api/despachos/?generadas=1").json()["results"][0]
        self.assertEqual(fila["recibida_por_nombre"], "Ana Ruiz")
