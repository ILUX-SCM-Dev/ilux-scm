"""D33: la contraseña puede llevar el nombre de la persona, pero no ser solo el nombre. Con las claves de siempre."""

import os
from io import StringIO
from unittest import mock

from django.core.cache import cache
from django.core.management import CommandError, call_command
from django.test import TestCase
from rest_framework.test import APIClient

from .models import ficha_de
from .permisos import OPERATIVO
from .pruebas import usuario

ANTES = "Clave-de-prueba-2026"


class ClaveConNombreTests(TestCase):
    def setUp(self):
        cache.clear()
        self.u = usuario("ana.prueba", OPERATIVO, first_name="Ana María", last_name="Pruebá Gómez", password=ANTES)
        self.c = APIClient()
        self.c.force_authenticate(self.u)

    def cambiar(self, nueva, actual=ANTES):
        return self.c.post("/api/auth/cambiar-clave/", {"actual": actual, "nueva": nueva}, format="json")

    def test_se_acepta_la_que_lleva_el_nombre(self):
        actual = ANTES
        for nueva in ("ana.prueba2027", "Ana María 2027", "anamariapruebagomez1"):
            with self.subTest(nueva=nueva):
                self.assertEqual(self.cambiar(nueva, actual).status_code, 200)
                self.u.refresh_from_db()
                self.assertTrue(self.u.check_password(nueva))
                actual = nueva

    def test_se_rechaza_la_que_es_solo_el_usuario_o_el_nombre(self):
        self.u.first_name = "Maximiliano"
        self.u.save()
        for nueva in ("ana.prueba", "ANA.PRUEBA", "a n a  p r u e b a", "maximiliano", "Maximiliano Prueba Gomez"):
            with self.subTest(nueva=nueva):
                r = self.cambiar(nueva)
                self.assertEqual(r.status_code, 400)
                self.assertIn("no puede ser solo tu nombre o tu usuario", r.json()["errores"]["nueva"][0])

    def test_lo_demas_se_conserva_y_dice_como_se_arregla(self):
        casos = {"corta1": "10 caracteres o más", "8264930175": "Agrégale letras", "qwertyuiop": "Es de las más usadas"}
        for nueva, dice in casos.items():
            with self.subTest(nueva=nueva):
                r = self.cambiar(nueva)
                self.assertEqual(r.status_code, 400)
                self.assertIn(dice, " ".join(r.json()["errores"]["nueva"]))
        self.assertEqual(list(self.cambiar("Otra-clave-2027", "no es").json()["errores"]), ["actual"])

    def test_aplica_igual_con_clave_temporal(self):
        f = ficha_de(self.u)
        f.debe_cambiar_clave = True
        f.save()
        self.assertEqual(self.cambiar("ana.prueba").status_code, 400)
        self.assertEqual(self.cambiar("ana.prueba2027").json()["user"]["debe_cambiar_clave"], False)

    def test_aplica_igual_en_los_comandos(self):
        almacen = usuario("almacen", OPERATIVO, first_name="Almacén", last_name="Demo", password=ANTES)
        admin = usuario("admin", OPERATIVO, password=ANTES)
        with mock.patch.dict(os.environ, {"SCM_CLAVE": "almacen demo"}):
            with self.assertRaisesMessage(CommandError, "no puede ser solo tu nombre"):
                call_command("fijar_claves", stdout=StringIO())
        for u in (almacen, admin):  # si a uno no le sirve, no queda ninguno a medias
            u.refresh_from_db()
            self.assertTrue(u.check_password(ANTES))
        with mock.patch(
            "django.contrib.auth.management.commands.changepassword.getpass.getpass", return_value="ana.prueba"
        ):
            with self.assertRaises(CommandError):
                call_command("changepassword", "ana.prueba", stdout=StringIO(), stderr=StringIO())
