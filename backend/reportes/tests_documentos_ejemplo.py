"""#202: el paquete de documentos de ejemplo. Datos sintéticos."""

import json
import tempfile
from io import StringIO
from pathlib import Path
from unittest import mock

from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings

from remisiones.management.commands.datos_sinteticos import Command


@override_settings(DEBUG=True)
class DocumentosEjemploTests(TestCase):
    @mock.patch.object(Command, "GRANDES", ())
    def test_baja_los_documentos_de_cada_escenario(self):
        with tempfile.TemporaryDirectory() as d:
            escenarios, carpeta = Path(d) / "escenarios.json", Path(d) / "documentos"
            call_command("datos_sinteticos", salida=str(escenarios), stdout=StringIO())
            args = {"escenarios": str(escenarios), "carpeta": str(carpeta), "stdout": StringIO()}
            call_command("documentos_ejemplo", **args)
            hechos = json.loads(escenarios.read_text(encoding="utf-8"))
            nombres = {f.name for f in carpeta.iterdir()}
            # El PDF y el Excel de cada recepción, y todas las versiones de las remisiones modificadas
            for nombre in (n for n, x in hechos.items() if "recepcion" in x):
                self.assertLessEqual({f"{nombre}_soporte.pdf", f"{nombre}_soporte.xlsx"}, nombres)
            self.assertLessEqual({"remision_modificada_v1.pdf", "remision_modificada_v2.pdf"}, nombres)
            self.assertIn("consolidado.xlsx", nombres)
            self.assertTrue(all(f.read_bytes()[:4] == b"%PDF" for f in carpeta.glob("*.pdf")))
            self.assertTrue(Path(f"{carpeta}.zip").exists())
            with self.assertRaisesMessage(CommandError, "no está vacía"):  # no mezcla dos tandas
                call_command("documentos_ejemplo", **args)

    @override_settings(DEBUG=False)
    def test_no_corre_en_produccion(self):
        with self.assertRaisesMessage(CommandError, "Solo corre en desarrollo"):
            call_command("documentos_ejemplo", escenarios="x.json", carpeta="x", stdout=StringIO())
