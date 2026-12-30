"""AUD-130: una firma o un logo dañados se rechazan al llegar y no tumban ningún documento. Datos sintéticos."""

import struct
import uuid
import zlib
from base64 import b64encode
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from rest_framework.test import APITestCase

from auditoria.models import ImagenFirma
from configuracion.models import Empresa
from recepcion import documentos as soporte
from recepcion.models import Recepcion
from recepcion.tests import Base
from solicitudes import documentos as doc_solicitud
from solicitudes.models import Autorizacion, Solicitud

from . import documentos
from .models import Remision
from .serializers import FirmaEntradaSerializer


def url(png):
    return "data:image/png;base64," + b64encode(png).decode()


def png(ancho, alto):
    buf = BytesIO()
    Image.effect_noise((ancho, alto), 60).convert("RGBA").save(buf, "PNG")
    return buf.getvalue()


def png_que_dice(ancho, alto):
    """Un PNG de pocos bytes que dice medir lo que sea."""

    def pieza(tipo, datos):
        return struct.pack(">I", len(datos)) + tipo + datos + struct.pack(">I", zlib.crc32(tipo + datos))

    cabeza = pieza(b"IHDR", struct.pack(">IIBBBBB", ancho, alto, 8, 0, 0, 0, 0))
    return b"\x89PNG\r\n\x1a\n" + cabeza + pieza(b"IDAT", zlib.compress(b"\0")) + pieza(b"IEND", b"")


BUENA = png(200, 80)
CORTADA = BUENA[: len(BUENA) // 2]


class FirmaQueLlegaTests(Base, APITestCase):
    def por_firmar(self):
        c, sid = self.como(self.op), str(uuid.uuid4())
        datos = {"id": sid, "proyecto": self.p.id, "fecha_requerida": "2030-01-10"}
        c.post(
            "/api/solicitudes/",
            {**datos, "elementos": [{"material": self.cable.id, "cantidad": "3"}]},
            format="json",
        )
        return c.post(f"/api/solicitudes/{sid}/enviar/", {"version": 1}, format="json").json()

    def aprobar(self, s, firma):
        return self.como(self.lider).post(
            f"/api/solicitudes/{s['id']}/aprobar-revision/", {"version": s["version"], "firma": firma}, format="json"
        )

    def test_una_firma_mala_no_autoriza_la_solicitud(self):
        s = self.por_firmar()
        for mala in (CORTADA, BUENA[:60], png_que_dice(60_000, 60_000), png_que_dice(9_000, 9_000), png(4, 4)):
            r = self.aprobar(s, url(mala))
            self.assertEqual(r.status_code, 400, r.content)
            self.assertIn("irma", r.json()["detail"])
        self.assertEqual(Solicitud.objects.get(pk=s["id"]).estado, "EN_REVISION")
        self.assertFalse(Autorizacion.objects.filter(solicitud_id=s["id"]).exists())
        self.assertEqual(self.aprobar(s, url(BUENA)).status_code, 200)

    def test_las_medidas_de_cualquier_pantalla_pasan(self):
        for ancho, alto in ((288, 210), (984, 630), (4800, 840)):
            buf = BytesIO()
            Image.new("RGBA", (ancho, alto)).save(buf, "PNG")
            f = FirmaEntradaSerializer(data={"imagen": url(buf.getvalue())})
            self.assertTrue(f.is_valid(), (ancho, f.errors))

    def test_al_recibir_se_rechaza_con_su_motivo_y_no_con_500(self):
        _, d = self.despachada()
        q = self.escanear(d).json()
        r, _ = self.recibir(q, firma=url(CORTADA))
        self.assertEqual(r.status_code, 400, r.content[:200])  # con 500 el celular lo reintentaba para siempre
        self.assertIn("La firma llegó incompleta", r.json()["detail"])
        self.assertEqual(self.recibir(q)[0].status_code, 201)


class DocumentosConImagenDanadaTests(Base, APITestCase):
    def test_los_tres_documentos_salen(self):
        s, d = self.despachada()
        self.assertEqual(self.recibir(self.escanear(d).json())[0].status_code, 201)
        danada = ImagenFirma.guardar(CORTADA)
        Recepcion.objects.update(imagen_firma=danada)
        Autorizacion.objects.update(imagen_firma=danada)
        Empresa.objects.update(logo=CORTADA, logo_tipo="image/png")
        rem = Remision.objects.get(pk=d["id"])
        for pdf in (
            documentos.generar_pdf(rem),
            soporte.generar(Recepcion.objects.get(remision=rem)),
            doc_solicitud.generar_pdf(Solicitud.objects.get(pk=s["id"]), True),
        ):
            self.assertTrue(pdf.startswith(b"%PDF"))


class LogoTests(Base, APITestCase):
    def test_medidas_exageradas_responden_con_su_mensaje(self):
        for lado in (60_000, 12_000):
            logo = SimpleUploadedFile("logo.png", png_que_dice(lado, lado), content_type="image/png")
            r = self.como(self.admin).put("/api/configuracion/logo/", {"logo": logo}, format="multipart")
            self.assertEqual(r.status_code, 400, r.content[:200])
            self.assertIn("mide más de 2000 px", r.content.decode())
        self.assertFalse(Empresa.actual().tiene_logo)
