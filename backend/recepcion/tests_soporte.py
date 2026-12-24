"""#51: soporte de recepción en PDF, desde la foto de la versión firmada (RN8, RN9, D25). Datos sintéticos."""

import hashlib
from decimal import Decimal
from io import BytesIO
from unittest import mock

from openpyxl import load_workbook
from rest_framework.test import APIClient, APITestCase

from auditoria.models import Registro
from catalogo.models import Material
from cuentas.permisos import OPERATIVO
from cuentas.pruebas import usuario

from . import documentos
from .models import Recepcion
from .tests import Base
from .tests_rn8 import imagenes


class Recibida(Base):
    def recibida(self, **kw):
        _, d = self.despachada()
        q = self.escanear(d).json()
        res, cuerpo = self.recibir(q, **kw)
        self.assertEqual(res.status_code, 201, res.content)
        return d, Recepcion.objects.get(pk=cuerpo["id"])

    def bajar(self, rec, u=None):
        return self.como(u or self.alm).get(f"/api/recepciones/{rec.pk}/pdf/")


class SoporteTests(Recibida, APITestCase):
    def test_al_recibir_se_guarda_el_soporte_con_su_huella_y_la_descarga_es_ese_mismo(self):
        _, rec = self.recibida()
        self.assertTrue(rec.pdf_sha256)
        guardado = bytes(rec.pdf_oficial)
        self.assertEqual(hashlib.sha256(guardado).hexdigest(), rec.pdf_sha256)
        self.assertEqual(imagenes(guardado), 1)  # la firma
        reg = Registro.objects.filter(accion=Registro.Accion.RECIBIR).latest("fecha")
        self.assertEqual(reg.cambios["soporte_sha256"], rec.pdf_sha256)
        r = self.bajar(rec)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.content, guardado)
        self.assertIn(f"Soporte_recepcion_{rec.remision.numero_texto}_v1.pdf", r["Content-Disposition"])

    def test_no_se_sobrescribe_aunque_cambien_el_catalogo_y_la_remision(self):
        d, rec = self.recibida()
        antes = rec.pdf_sha256
        Material.objects.filter(pk=self.cable.pk).update(nombre="Cable renombrado")
        self.assertFalse(documentos.guardar(rec))
        rec.refresh_from_db()
        self.assertEqual(rec.pdf_sha256, antes)
        self.assertEqual(hashlib.sha256(self.bajar(rec).content).hexdigest(), antes)
        self.assertEqual(
            Registro.objects.filter(accion=Registro.Accion.GENERAR, modelo="recepcion.Recepcion").count(), 0
        )

    def test_las_filas_salen_de_la_foto_de_la_version_firmada_no_del_catalogo_ni_de_la_vigente(self):
        _, d = self.despachada()
        q = self.escanear(d).json()  # el celular guardó la versión 1 (cable 5,25)
        Material.objects.filter(pk=self.cable.pk).update(nombre="Cable renombrado")
        g = self.como(self.alm).get(f"/api/despachos/{d['id']}/").json()
        self.como(self.alm).post(
            f"/api/despachos/{d['id']}/modificar/",
            {
                "version": g["version"],
                "motivo": "Corrección",
                "elementos": [{"material": self.cable.id, "cantidad": "3"}],
            },
            format="json",
        )
        res, cuerpo = self.recibir(q, version=1)
        self.assertEqual(res.status_code, 201, res.content)
        rec = Recepcion.objects.get(pk=cuerpo["id"])
        filas = documentos.filas_de(rec)
        self.assertEqual(
            [(f["nombre"], f["enviado"], f["resultado"]) for f in filas],
            [("Cable", "5.25", "Recibido"), ("Tubo", "2.00", "Recibido")],
        )
        self.assertEqual(imagenes(bytes(rec.pdf_oficial)), 1)  # el soporte de la versión firmada sí lleva la firma

    def test_novedad_en_las_filas(self):
        _, d = self.despachada()
        q = self.escanear(d).json()
        cable, tubo = q["elementos"]
        res, cuerpo = self.recibir(
            q,
            resultados=[
                {"elemento": cable["id"], "resultado": "NOVEDAD", "recibido": "5", "novedad": "Faltó un pedazo"},
                {"elemento": tubo["id"], "resultado": "RECIBIDO"},
            ],
        )
        self.assertEqual(res.status_code, 201, res.content)
        filas = documentos.filas_de(Recepcion.objects.get(pk=cuerpo["id"]))
        self.assertEqual(
            (filas[0]["resultado"], filas[0]["recibido"], filas[0]["novedad"]),
            ("Con novedad", "5.00", "Faltó un pedazo"),
        )

    def test_permisos_de_la_matriz(self):
        _, rec = self.recibida()
        otro = usuario("op3", OPERATIVO)
        for u in (self.op, self.op2, self.alm, self.lider, self.dir, self.admin):  # op pidió, op2 recibió
            self.assertEqual(self.bajar(rec, u).status_code, 200, u.username)
        r = self.bajar(rec, otro)
        self.assertEqual(r.status_code, 403)
        self.assertIn("tus solicitudes", r.json()["detail"])
        self.assertIn(APIClient().get(f"/api/recepciones/{rec.pk}/pdf/").status_code, (401, 403))
        self.assertEqual(self.como(self.alm).get(f"/api/recepciones/{self.op.pk:032x}/pdf/").status_code, 404)

    def test_una_recepcion_anterior_lo_arma_una_vez_al_pedirlo_con_la_leyenda_y_en_la_bitacora(self):
        _, rec = self.recibida()
        Recepcion.objects.filter(pk=rec.pk).update(pdf_oficial=None, pdf_sha256="")  # como antes del #51
        with mock.patch.object(documentos, "generar", wraps=documentos.generar) as gen:
            primero = self.bajar(rec, self.op2).content
            segundo = self.bajar(rec).content
        self.assertEqual(gen.call_count, 1)
        self.assertTrue(gen.call_args.kwargs["despues_de_la_firma"])
        self.assertEqual(primero, segundo)
        rec.refresh_from_db()
        self.assertEqual(hashlib.sha256(primero).hexdigest(), rec.pdf_sha256)
        reg = Registro.objects.get(accion=Registro.Accion.GENERAR, modelo="recepcion.Recepcion")
        self.assertEqual((reg.usuario, reg.cambios["despues_de_la_firma"]), (self.op2, True))

    def test_el_detalle_dice_quien_recibio(self):
        d, rec = self.recibida()
        self.assertEqual(
            self.como(self.alm).get(f"/api/despachos/{d['id']}/").json()["recepcion"]["receptor"], self.op2.pk
        )


class SoporteExcelTests(Recibida, APITestCase):
    """PR 2 del #51: el Excel del soporte, armado al pedirlo desde la misma foto que el PDF."""

    def excel(self, rec, u=None):
        return self.como(u or self.alm).get(f"/api/recepciones/{rec.pk}/excel/")

    def leer(self, r):
        wb = load_workbook(BytesIO(r.content))
        datos = dict(wb["Soporte"].iter_rows(min_row=2, values_only=True))
        filas = list(wb["Elementos"].iter_rows(min_row=2, values_only=True))
        return datos, filas, wb

    def test_excel_de_la_version_firmada_con_las_huellas_y_sin_precios(self):
        _, d = self.despachada()
        q = self.escanear(d).json()
        Material.objects.filter(pk=self.cable.pk).update(nombre="Cable renombrado")
        g = self.como(self.alm).get(f"/api/despachos/{d['id']}/").json()
        self.como(self.alm).post(
            f"/api/despachos/{d['id']}/modificar/",
            {
                "version": g["version"],
                "motivo": "Corrección",
                "elementos": [{"material": self.cable.id, "cantidad": "3"}],
            },
            format="json",
        )
        cable, tubo = q["elementos"]
        res, cuerpo = self.recibir(
            q,
            version=1,
            resultados=[
                {"elemento": cable["id"], "resultado": "NOVEDAD", "recibido": "5", "novedad": "Faltó un pedazo"},
                {"elemento": tubo["id"], "resultado": "RECIBIDO"},
            ],
        )
        self.assertEqual(res.status_code, 201, res.content)
        rec = Recepcion.objects.get(pk=cuerpo["id"])
        r = self.excel(rec)
        self.assertEqual(r.status_code, 200)
        self.assertIn(f"Soporte_recepcion_{rec.remision.numero_texto}_v1.xlsx", r["Content-Disposition"])
        datos, filas, wb = self.leer(r)
        self.assertEqual((datos["Versión firmada"], datos["Recibido por"], datos["Novedades"]), (1, "Ana Ruiz", "Sí"))
        self.assertEqual(datos["Huella de la firma (SHA-256)"], rec.firma_sha256)
        self.assertEqual(datos["Huella del PDF del soporte (SHA-256)"], rec.pdf_sha256)
        self.assertIn("Versión desactualizada al firmar", datos)
        self.assertEqual(
            filas,
            [
                ("100", "Cable", "MT", Decimal("5.25"), Decimal("5"), "Con novedad", "Faltó un pedazo"),
                ("200", "Tubo", "UND", Decimal("2"), Decimal("2"), "Recibido", None),
            ],
        )
        self.assertEqual(set(wb.sheetnames), {"Soporte", "Elementos"})
        self.assertEqual(list(wb["Elementos"].tables), ["Elementos"])  # tabla de Excel en la fila 1 (Power Automate)
        self.assertFalse(wb["Soporte"]._images)  # la firma va en el PDF, no en el Excel

    def test_excel_con_los_permisos_de_la_matriz(self):
        _, rec = self.recibida()
        for u in (self.op, self.op2, self.alm, self.lider, self.dir, self.admin):
            self.assertEqual(self.excel(rec, u).status_code, 200, u.username)
        self.assertEqual(self.excel(rec, usuario("op3", OPERATIVO)).status_code, 403)

    def test_excel_de_una_recepcion_vieja_arma_antes_el_pdf_una_sola_vez(self):
        _, rec = self.recibida()
        Recepcion.objects.filter(pk=rec.pk).update(pdf_oficial=None, pdf_sha256="")
        datos, _, _ = self.leer(self.excel(rec))
        self.excel(rec)
        rec.refresh_from_db()
        self.assertTrue(rec.pdf_sha256)
        self.assertEqual(datos["Huella del PDF del soporte (SHA-256)"], rec.pdf_sha256)
        self.assertEqual(
            Registro.objects.filter(accion=Registro.Accion.GENERAR, modelo="recepcion.Recepcion").count(), 1
        )
