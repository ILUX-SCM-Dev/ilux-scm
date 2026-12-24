"""AUD-52 (#186): los documentos dicen el nombre con que se firmó, aunque después se edite el usuario."""

import hashlib
from io import BytesIO
from unittest import mock

from django.contrib.auth import get_user_model
from openpyxl import load_workbook
from rest_framework.test import APITestCase

from recepcion import documentos as doc_recepcion
from remisiones import documentos as doc_remision
from remisiones.models import Remision
from solicitudes import documentos as doc_solicitud
from solicitudes.models import Autorizacion, Solicitud

from .models import Recepcion
from .tests import Base

User = get_user_model()


class NombresTests(Base, APITestCase):
    def setUp(self):
        super().setUp()
        User.objects.filter(pk=self.lider.pk).update(first_name="Luz", last_name="Mora")
        self.lider.refresh_from_db()
        self.s, self.d = self.despachada()
        res, cuerpo = self.recibir(self.escanear(self.d).json())
        self.assertEqual(res.status_code, 201, res.content)
        self.rec = Recepcion.objects.get(pk=cuerpo["id"])

    def renombrar(self):
        User.objects.filter(pk__in=[self.lider.pk, self.op2.pk]).update(first_name="Otro", last_name="Nombre")

    def excel(self, ruta, hoja):
        r = self.como(self.lider).get(ruta)
        self.assertEqual(r.status_code, 200, r.content[:300])
        return list(load_workbook(BytesIO(r.content))[hoja].iter_rows(values_only=True))

    def nombres(self):
        """Quién recibió y quién autorizó, según cada documento y cada detalle."""
        soporte = dict(self.excel(f"/api/recepciones/{self.rec.pk}/excel/", "Soporte"))
        remision = dict(self.excel(f"/api/despachos/{self.d['id']}/excel/", "Remision"))
        cabeza, fila = self.excel("/api/reportes/consolidado/", "Remisiones")[:2]
        solicitud = str(self.excel(f"/api/solicitudes/{self.s['id']}/excel/", "Solicitud"))
        recibio = [
            soporte["Recibido por"],
            remision["Recibido por"].split(" · ")[0],
            dict(zip(cabeza, fila, strict=True))["Recibida por"],
        ]
        with mock.patch.object(doc_remision, "_escape", wraps=doc_remision._escape) as texto:
            doc_remision.generar_pdf(Remision.objects.get(pk=self.d["id"]))
        recibio += [a.args[0] for a in texto.call_args_list if "Ruiz" in str(a.args[0]) or "Otro" in str(a.args[0])]
        with mock.patch.object(doc_solicitud, "_escape", wraps=doc_solicitud._escape) as texto:
            doc_solicitud.generar_pdf(Solicitud.objects.get(pk=self.s["id"]), ver_firmas=False)
        autorizo = [a.args[0] for a in texto.call_args_list if "Mora" in str(a.args[0]) or "Otro" in str(a.args[0])]
        return recibio, autorizo, solicitud

    def test_editar_el_usuario_no_cambia_ningun_documento(self):
        pdf = self.rec.pdf_sha256
        antes = self.nombres()
        self.assertEqual((antes[0], antes[1]), (["Ana Ruiz"] * 4, ["Luz Mora"]))
        self.assertIn("Luz Mora", antes[2])
        self.renombrar()
        self.assertEqual(self.nombres(), antes)
        # Las pantallas de detalle muestran la misma evidencia
        det = self.como(self.lider).get(f"/api/despachos/{self.d['id']}/").json()
        self.assertEqual(det["recepcion"]["receptor_nombre"], "Ana Ruiz")
        sol = self.como(self.lider).get(f"/api/solicitudes/{self.s['id']}/").json()
        self.assertEqual(sol["autorizaciones"][0]["usuario_nombre"], "Luz Mora")
        # El PDF oficial del soporte es el mismo archivo
        r = self.como(self.alm).get(f"/api/recepciones/{self.rec.pk}/pdf/")
        self.assertEqual(hashlib.sha256(r.content).hexdigest(), pdf)

    def test_una_firma_anterior_usa_el_nombre_de_hoy_y_lo_dice(self):
        Recepcion.objects.update(receptor_nombre="")
        Autorizacion.objects.update(usuario_nombre="")
        self.renombrar()
        recibio, autorizo, solicitud = self.nombres()
        self.assertEqual((set(recibio), autorizo), ({"Otro Nombre (nombre actual)"}, ["Otro Nombre (nombre actual)"]))
        self.assertIn("Otro Nombre (nombre actual)", solicitud)

    def test_la_version_sin_firma_nombra_a_quien_firmo_la_otra(self):
        g = self.como(self.alm).get(f"/api/despachos/{self.d['id']}/").json()
        cuerpo = {
            "version": g["version"],
            "motivo": "Corrección",
            "elementos": [{"material": self.cable.id, "cantidad": "3"}],
        }
        r = self.como(self.alm).post(f"/api/despachos/{self.d['id']}/modificar/", cuerpo, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.renombrar()
        datos = dict(self.excel(f"/api/despachos/{self.d['id']}/excel/", "Remision"))
        self.assertIn("La recepción que firmó Ana Ruiz el", datos["Recepción"])

    def test_el_soporte_que_se_arma_despues_usa_el_nombre_guardado(self):
        self.renombrar()
        rec = Recepcion.objects.get(pk=self.rec.pk)
        with mock.patch.object(doc_recepcion, "_escape", wraps=doc_recepcion._escape) as texto:
            doc_recepcion.generar(rec, despues_de_la_firma=True)
        dichos = [str(a.args[0]) for a in texto.call_args_list]
        self.assertIn("Ana Ruiz", dichos)
        self.assertNotIn("Otro Nombre", dichos)
