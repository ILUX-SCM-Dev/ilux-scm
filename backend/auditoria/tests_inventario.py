"""#192: el inventario dice si una base restaurada es igual a la de origen, tabla por tabla. Datos sintéticos."""

import base64
import json
import tempfile
from io import StringIO
from pathlib import Path

from django.core.management import CommandError, call_command
from django.db import connection
from rest_framework.test import APITestCase

from proyectos.models import Cliente
from recepcion.models import Recepcion
from recepcion.tests import FIRMA, Base

from .models import ImagenFirma


class InventarioTests(Base, APITestCase):
    def setUp(self):
        super().setUp()
        _, d = self.despachada()
        self.assertEqual(self.recibir(self.escanear(d).json())[0].status_code, 201)
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.antes = str(Path(carpeta.name) / "antes.json")

    def correr(self, **kw):
        salida = StringIO()
        call_command("inventario_integridad", stdout=salida, **kw)
        return salida.getvalue()

    def test_la_misma_base_es_igual(self):
        texto = self.correr(salida=self.antes)
        self.assertIn("PDF de remisión: 1 · soportes de recepción: 1", texto)
        self.assertIn("Igual al inventario anterior", self.correr(comparar=self.antes))

    def test_dice_en_que_tabla_cambio_un_dato_aunque_haya_las_mismas_filas(self):
        self.correr(salida=self.antes)
        Cliente.objects.filter(pk=Cliente.objects.first().pk).update(nombre="Otro nombre")
        with self.assertRaisesMessage(CommandError, "proyectos_cliente › huella"):
            self.correr(comparar=self.antes)

    def test_dice_si_faltan_filas_o_migraciones(self):
        self.correr(salida=self.antes)
        inv = json.loads(Path(self.antes).read_text(encoding="utf-8"))
        inv["tablas"]["auditoria_registro"]["filas"] += 1
        inv["migraciones"].append("recepcion.9999_otra")
        Path(self.antes).write_text(json.dumps(inv), encoding="utf-8")
        with self.assertRaises(CommandError) as e:
            self.correr(comparar=self.antes)
        self.assertIn("auditoria_registro › filas", str(e.exception))
        self.assertIn("recepcion.9999_otra solo está antes", str(e.exception))

    def test_dice_si_se_perdio_la_proteccion_de_la_bitacora(self):
        self.correr(salida=self.antes)
        with connection.cursor() as c:
            c.execute("SET CONSTRAINTS ALL IMMEDIATE")
            c.execute("ALTER TABLE auditoria_registro DISABLE TRIGGER USER")
        with self.assertRaisesMessage(CommandError, "protecciones › disparadores: auditoria_registro."):
            self.correr(comparar=self.antes)

    def test_un_documento_o_una_firma_que_no_coinciden_con_su_huella_son_error(self):
        otra = ImagenFirma.guardar(base64.b64decode(FIRMA.split(",", 1)[1]) + b"otra")
        Recepcion.objects.update(pdf_sha256="0" * 64, imagen_firma=otra)
        with self.assertRaisesMessage(CommandError, "2 documento(s) o firma(s) no coinciden"):
            self.correr()

    def test_el_archivo_no_lleva_datos(self):
        self.correr(salida=self.antes)
        texto = Path(self.antes).read_text(encoding="utf-8")
        for dato in Cliente.objects.values_list("nombre", flat=True):
            self.assertNotIn(dato, texto)
