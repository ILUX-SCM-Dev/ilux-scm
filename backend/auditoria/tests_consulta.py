"""Consulta de la bitácora (§12, #54). #165: historial de una remisión, desde la preparación hasta el soporte de su
recepción, solo para quien ve la bitácora. Datos sintéticos."""

from django.core.exceptions import PermissionDenied
from rest_framework.test import APIClient, APITestCase

from auditoria.models import Registro
from recepcion.models import Recepcion
from recepcion.tests_soporte import Recibida
from remisiones.models import Remision


class HistorialRemisionTests(Recibida, APITestCase):
    def historial(self, d, u=None):
        return self.como(u or self.lider).get(f"/api/despachos/{d['id']}/historial/")

    def test_de_la_preparacion_al_soporte_armado_despues_de_la_firma(self):
        d, rec = self.recibida()
        Recepcion.objects.filter(pk=rec.pk).update(pdf_oficial=None, pdf_sha256="")  # como antes del #51
        self.assertEqual(self.como(self.op2).get(f"/api/recepciones/{rec.pk}/pdf/").status_code, 200)
        r = self.historial(d)
        self.assertEqual(r.status_code, 200, r.content)
        h = r.json()
        self.assertEqual([x["accion"] for x in h], ["CREAR", "MODIFICAR", "GENERAR", "DESPACHAR", "RECIBIR", "GENERAR"])
        despacho = h[3]
        self.assertEqual(despacho["usuario_nombre"], "Andrés")
        self.assertEqual(despacho["accion_nombre"], "Despachó")
        self.assertEqual(despacho["cambios"]["estado"], ["Generada", "Despachada"])
        self.assertEqual(despacho["cambios"]["conductor"], [None, "Luis"])
        self.assertEqual(h[4]["usuario_nombre"], "Ana Ruiz")  # quien recibió con su sesión (D16)
        self.assertTrue(h[5]["cambios"]["despues_de_la_firma"])
        # Sin IP ni dispositivo: eso es de la bitácora general (#166)
        self.assertEqual(set(h[0]), {"fecha", "usuario_nombre", "accion", "accion_nombre", "cambios", "detalle"})

    def test_no_trae_lo_de_otra_remision_ni_lo_de_su_solicitud(self):
        s = self.autorizada()
        una = self.remision(s, [{"material": self.cable.id, "cantidad": "2"}])
        otra = self.remision(s, [{"material": self.tubo.id, "cantidad": "1"}])
        h = self.historial(una).json()
        # Ni la otra remisión ni los cambios de estado de la solicitud (cada documento muestra el suyo)
        self.assertEqual([x["accion"] for x in h], ["CREAR", "MODIFICAR", "GENERAR"])
        self.assertEqual(h[2]["cambios"]["numero"], Remision.objects.get(pk=una["id"]).numero_texto)
        self.assertNotIn(Remision.objects.get(pk=otra["id"]).numero_texto, str(h))

    def test_solo_para_quien_ve_la_bitacora(self):
        _, d = self.despachada()
        for u, codigo in (
            (self.lider, 200),
            (self.dir, 200),
            (self.admin, 200),
            (self.alm, 404),  # ve la remisión, pero no la bitácora
            (self.op, 404),
            (self.op2, 404),
        ):
            self.assertEqual(self.historial(d, u).status_code, codigo, u.username)
        self.assertIn(APIClient().get(f"/api/despachos/{d['id']}/historial/").status_code, (401, 403))

    def test_una_remision_que_no_existe_da_404(self):
        r = self.como(self.lider).get("/api/despachos/00000000-0000-0000-0000-000000000000/historial/")
        self.assertEqual(r.status_code, 404)

    def test_consultar_no_escribe_en_la_bitacora(self):
        _, d = self.despachada()
        antes = Registro.objects.count()
        self.historial(d)
        self.historial(d, self.dir)
        self.assertEqual(Registro.objects.count(), antes)

    def test_la_regla_vive_en_la_capa_de_servicios(self):
        from auditoria import consulta
        from remisiones import despacho

        _, d = self.despachada()
        rem = Remision.objects.get(pk=d["id"])
        for u in (self.alm, self.op):
            with self.assertRaises(PermissionDenied):
                despacho.historial(u, rem)
            with self.assertRaises(PermissionDenied):
                consulta.historial(u, rem)
        self.assertTrue(despacho.historial(self.dir, rem).exists())
