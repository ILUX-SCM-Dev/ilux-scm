"""AUD-90: poner la identidad de la empresa por comando y al recrear la base de demostración."""

import io
import json
import tempfile
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.test import TestCase

from auditoria.models import Registro
from cuentas.permisos import ADMIN, LIDER
from cuentas.pruebas import usuario

from .models import Empresa
from .tests import imagen

EJEMPLO = settings.BASE_DIR.parent / "docs" / "operacion" / "ejemplos" / "empresa.json"


class ConCarpeta(TestCase):
    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.carpeta = Path(carpeta.name)
        self.logo = self.carpeta / "logo.png"
        self.logo.write_bytes(imagen().read())


class ConfigurarEmpresaTests(ConCarpeta):
    def setUp(self):
        super().setUp()
        usuario("jefa", ADMIN)

    def correr(self, *args, quien="jefa", **opts):
        salida = io.StringIO()
        call_command("configurar_empresa", *args, usuario=quien, stdout=salida, **opts)
        return salida.getvalue()

    def test_pone_los_datos_y_el_logo_y_queda_en_la_bitacora(self):
        self.assertIn("Empresa configurada", self.correr(str(EJEMPLO), logo=str(self.logo), telefono="604 111 1111"))
        e = Empresa.actual()
        ejemplo = json.loads(EJEMPLO.read_text(encoding="utf-8"))
        self.assertEqual((e.nombre, e.nit), (ejemplo["nombre"], ejemplo["nit"]))
        self.assertEqual((e.telefono, e.falta_identidad), ("604 111 1111", []))  # lo de la orden gana sobre el archivo
        registros = Registro.objects.filter(accion=Registro.Accion.CONFIGURAR)
        self.assertEqual({r.usuario.username for r in registros}, {"jefa"})
        self.assertEqual(registros.count(), 2)

    def test_si_algo_esta_mal_lo_dice_y_no_cambia_nada(self):
        malo = self.carpeta / "malo.png"
        malo.write_text("no es una imagen")
        otra = self.carpeta / "otra.json"
        otra.write_text('{"nombr": "X"}')
        usuario("lider1", LIDER)
        casos = [
            ("no es una imagen", [str(EJEMPLO)], {"logo": str(malo)}),
            ("No se reconoce: nombr", [str(otra)], {}),
            ("muy oscuro", [], {"nombre": "X", "color_principal": "#111111"}),
            ("correo", [], {"nombre": "X", "correo": "sin-arroba"}),
            ("no es administrador", [], {"nombre": "X", "quien": "lider1"}),
            ("No hay un usuario", [], {"nombre": "X", "quien": "nadie"}),
            ("Di qué cambiar", [], {}),
        ]
        for mensaje, args, opts in casos:
            with self.subTest(mensaje), self.assertRaisesMessage(CommandError, mensaje):
                self.correr(*args, **opts)
        self.assertEqual((Empresa.actual().version, Empresa.actual().nombre), (0, "Mi empresa"))


class CargarDemoTests(ConCarpeta):
    def demo(self):
        call_command("cargar_demo", catalogo="(sin)", identidad=str(self.carpeta), stdout=(s := io.StringIO()))
        return s.getvalue()

    def test_pone_la_identidad_en_una_base_nueva_y_no_la_vuelve_a_poner(self):
        (self.carpeta / "empresa.json").write_text('{"nombre": "Demo Uno"}', encoding="utf-8")
        self.assertIn("Nombre y logo", self.demo())
        self.assertEqual((Empresa.actual().nombre, Empresa.actual().falta_identidad), ("Demo Uno", []))
        (self.carpeta / "empresa.json").write_text('{"nombre": "Demo Dos"}', encoding="utf-8")
        self.assertNotIn("Nombre y logo", self.demo())
        self.assertEqual(Empresa.actual().nombre, "Demo Uno")

    def test_no_pisa_lo_que_alguien_ya_configuro(self):
        (self.carpeta / "empresa.json").write_text('{"nombre": "Demo", "nit": "1", "telefono": "2"}', encoding="utf-8")
        Empresa.objects.update(nit="900")
        self.demo()
        e = Empresa.actual()
        self.assertEqual((e.nombre, e.nit, e.telefono), ("Demo", "900", "2"))
        Empresa.objects.update(nombre="La de verdad", logo=None)
        self.demo()
        self.assertEqual((Empresa.actual().nombre, Empresa.actual().tiene_logo), ("La de verdad", False))

    def test_sin_los_dos_archivos_o_con_uno_malo_la_demo_sigue(self):
        self.demo()
        (self.carpeta / "empresa.json").write_text("{", encoding="utf-8")
        self.assertIn("No se pudo poner la identidad", self.demo())
        self.assertEqual(Empresa.actual().nombre, "Mi empresa")
        self.assertTrue(get_user_model().objects.filter(username="operativo").exists())
