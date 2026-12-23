"""AUD-58: `diagnosticar_firmas` dice qué firmas no tienen imagen y por qué, sin cambiar nada. Datos sintéticos."""

import base64
import shutil
import tempfile
from io import StringIO
from pathlib import Path

from django.core.management import CommandError, call_command
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APITestCase

from recepcion.models import Recepcion
from recepcion.tests import FIRMA, Base
from solicitudes.models import Autorizacion

from .integridad import ALTERADA, BIEN, EN_DISCO, PERDIDA, SIN_CARPETA, SIN_HUELLA, diagnosticar
from .models import ImagenFirma

PNG = base64.b64decode(FIRMA.split(",", 1)[1])


def correr(carpeta):
    salida = StringIO()
    call_command("diagnosticar_firmas", carpeta=carpeta, stdout=salida)
    return salida.getvalue()


class BaseVaciaTests(TestCase):
    def test_sin_firmas_no_falla(self):
        self.assertIn("No hay firmas", correr("no-existe"))


class DiagnosticarFirmasTests(Base, APITestCase):
    def setUp(self):
        super().setUp()
        self.carpeta = Path(tempfile.mkdtemp(prefix="scm-aud58-"))
        self.addCleanup(shutil.rmtree, self.carpeta, ignore_errors=True)
        s, d = self.despachada()
        self.assertEqual(self.recibir(self.escanear(d).json())[0].status_code, 201)
        self.aut = Autorizacion.objects.get(solicitud_id=s["id"])
        self.rec = Recepcion.objects.get(remision_id=d["id"])

    def estados(self, carpeta=None):
        return {(tipo, pk): estado for tipo, pk, estado, _ in diagnosticar(carpeta or self.carpeta)}

    def test_todas_con_imagen(self):
        self.assertEqual(set(self.estados().values()), {BIEN})
        texto = correr(self.carpeta)
        self.assertIn("Autorización: 1 · Con su imagen", texto)
        self.assertIn("Recepción: 1 · Con su imagen", texto)
        self.assertNotIn("Por revisar", texto)

    def test_sin_imagen_dice_el_motivo_que_se_puede_comprobar(self):
        clave = ("Autorización", self.aut.pk)
        Autorizacion.objects.update(imagen_firma=None)
        self.assertEqual(self.estados()[clave], PERDIDA)
        self.assertEqual(self.estados("no-existe")[clave], SIN_CARPETA)
        (self.carpeta / "firmas").mkdir()
        (self.carpeta / "firmas" / "vieja.png").write_bytes(PNG)
        self.assertEqual(self.estados()[clave], EN_DISCO)
        self.assertIn("vieja.png", correr(self.carpeta))
        Autorizacion.objects.update(sha256="")
        self.assertEqual(self.estados()[clave], SIN_HUELLA)

    def test_una_imagen_que_no_es_la_firmada_termina_en_error(self):
        otra = ImagenFirma.guardar(PNG + b"otra")
        Recepcion.objects.update(imagen_firma=otra)
        self.assertEqual(self.estados()["Recepción", self.rec.pk], ALTERADA)
        with self.assertRaisesMessage(CommandError, "1 firma(s) con la imagen alterada"):
            correr(self.carpeta)

    def test_solo_lee_y_no_nombra_personas(self):
        Autorizacion.objects.update(imagen_firma=None)
        (self.carpeta / "x.png").write_bytes(PNG)
        with CaptureQueriesContext(connection) as c:
            texto = correr(self.carpeta)
        self.assertEqual({q["sql"].split()[0] for q in c} - {"SELECT", "DECLARE", "FETCH", "CLOSE"}, set())
        self.assertEqual([p.name for p in self.carpeta.rglob("*")], ["x.png"])
        self.assertNotIn("Ana", texto)
