"""#192: la base de prueba pasa por todos los estados y nunca se mezcla con datos que ya existan."""

import json
import tempfile
from io import StringIO
from pathlib import Path
from unittest import mock

from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings

from recepcion.models import Recepcion
from remisiones.management.commands.datos_sinteticos import Command
from solicitudes.models import Solicitud

from .models import Remision


@override_settings(DEBUG=True)
class DatosSinteticosTests(TestCase):
    def correr(self, **kw):
        call_command("datos_sinteticos", stdout=StringIO(), **kw)

    @mock.patch.object(Command, "GRANDES", ())
    def test_pasa_por_todos_los_estados_y_no_se_repite(self):
        with tempfile.TemporaryDirectory() as d:
            salida = Path(d) / "escenarios.json"
            self.correr(salida=str(salida))
            hecho = json.loads(salida.read_text(encoding="utf-8"))
        self.assertEqual(
            set(Solicitud.objects.values_list("estado", flat=True)) | {"EN_PROCESO_DESPACHO"},
            set(Solicitud.Estado.values),
        )
        self.assertEqual(
            set(Remision.objects.values_list("estado", flat=True)) | {"EN_PREPARACION"}, set(Remision.Estado.values)
        )
        self.assertTrue(Recepcion.objects.filter(version_desactualizada=True).exists())
        rem = Remision.objects.get(pk=hecho["remision_v2"]["remision"])
        self.assertEqual((rem.numero_texto, rem.vigente.numero), (hecho["remision_v2"]["remision_numero"], 2))
        antes = Solicitud.objects.count()
        with self.assertRaisesMessage(CommandError, "ya tiene solicitudes"):
            self.correr()
        self.assertEqual(Solicitud.objects.count(), antes)

    def test_nunca_en_produccion(self):
        with override_settings(DEBUG=False), self.assertRaisesMessage(CommandError, "nunca en producción"):
            self.correr()
