"""#210: la recepción es de todo o nada (AUD-51) y modificar la remisión después no altera lo recibido (AUD-49)."""

import hashlib
import uuid
from unittest import mock

from rest_framework.test import APITestCase

from auditoria.models import ImagenFirma, Registro
from notificaciones.models import Notificacion
from remisiones.models import Remision

from .models import Recepcion, RecepcionElemento
from .tests import Base


class RegresionTests(Base, APITestCase):
    def rastro(self, rem_id):
        rem = Remision.objects.get(pk=rem_id)
        return (
            rem.estado,
            rem.version,
            Recepcion.objects.count(),
            RecepcionElemento.objects.count(),
            ImagenFirma.objects.count(),
            Registro.objects.count(),
            Notificacion.objects.count(),
        )

    def test_si_falla_el_pdf_no_queda_nada_a_medias_y_el_reintento_funciona(self):
        _, d = self.despachada()
        q = self.escanear(d).json()
        antes = self.rastro(d["id"])
        clave = {"HTTP_IDEMPOTENCY_KEY": str(uuid.uuid4())}
        for cabeceras in ({}, clave):  # con señal y desde la cola
            falla = mock.patch("recepcion.documentos.generar", side_effect=RuntimeError("no se pudo armar"))
            with falla, self.assertRaises(RuntimeError):
                self.recibir(q, cabeceras=cabeceras)
            self.assertEqual(self.rastro(d["id"]), antes)  # ni recepción, ni imagen, ni bitácora, ni avisos
        res, _ = self.recibir(q, cabeceras=clave)  # la clave no quedó gastada
        self.assertEqual(res.status_code, 201, res.content)
        self.assertEqual((Recepcion.objects.count(), Remision.objects.get(pk=d["id"]).estado), (1, "RECIBIDA"))

    def test_modificar_una_recibida_con_novedades_no_toca_lo_recibido_y_avisa(self):
        _, d = self.despachada()
        q = self.escanear(d).json()
        cable, tubo = q["elementos"]
        res, cuerpo = self.recibir(
            q,
            resultados=[
                {"elemento": cable["id"], "resultado": "NOVEDAD", "recibido": "4", "novedad": "Faltó un tramo"},
                {"elemento": tubo["id"], "resultado": "RECIBIDO"},
            ],
        )
        self.assertEqual(res.status_code, 201, res.content)

        def recibido():
            rec = Recepcion.objects.get(pk=cuerpo["id"])
            campos = Recepcion.objects.filter(pk=rec.pk).values().get()
            campos["pdf_oficial"] = hashlib.sha256(bytes(rec.pdf_oficial)).hexdigest()
            foto = (rec.version.contenido, rec.version.contenido_sha256, hashlib.sha256(rec.version.pdf_oficial))
            return campos, list(rec.elementos.order_by("id").values()), foto[:2], foto[2].hexdigest()

        antes = recibido()
        g = self.como(self.alm).get(f"/api/despachos/{d['id']}/").json()
        Notificacion.objects.all().delete()
        r = self.como(self.alm).post(
            f"/api/despachos/{d['id']}/modificar/",
            {
                "version": g["version"],
                "motivo": "Se corrige el cable que llegó",
                "elementos": [{"material": self.cable.id, "cantidad": "4"}],
            },
            format="json",
        )
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(recibido(), antes)
        rem = Remision.objects.get(pk=d["id"])
        self.assertEqual(rem.estado, "RECIBIDA_NOVEDADES")
        v = rem.vigente
        self.assertEqual((v.numero, v.motivo, v.creada_por), (2, "Se corrige el cable que llegó", self.alm))
        self.assertIsNotNone(v.creada_en)
        reg = Registro.objects.filter(accion=Registro.Accion.MODIFICAR, modelo="remisiones.Remision").latest("fecha")
        self.assertEqual((reg.detalle, reg.usuario, reg.cambios["version"]), (v.motivo, self.alm, [1, 2]))
        avisados = set(Notificacion.objects.filter(tipo="remision.modificada").values_list("destinatario", flat=True))
        self.assertEqual(avisados, {self.op.pk, self.op2.pk})  # quien pidió y quien recibió
