"""AUD-124: los mensajes automáticos de Django («Ya existe un/a material con este/a codigo») no llegan a una persona."""

from importlib import import_module

from django.apps import apps
from django.conf import settings
from django.test import SimpleTestCase
from rest_framework import serializers
from rest_framework.test import APIClient, APITestCase

from catalogo.models import Grupo, Material
from cuentas.permisos import ADMIN
from cuentas.pruebas import usuario
from proyectos.models import Cliente

# Nadie escribe con ellos: el número de la solicitud lo pone el servidor y los grupos salen del catálogo
SOLO_PARA_LEER = {"GrupoSerializer", "SolicitudListaSerializer", "SolicitudSerializer"}


class RepetidosTests(APITestCase):
    def setUp(self):
        self.c = APIClient()
        self.c.force_authenticate(usuario("adm", ADMIN))
        grupo = Grupo.objects.create(nombre="CABLES")
        Material.objects.create(codigo="100", nombre="CABLE", grupo=grupo, unidad="MT")
        self.otro = Material.objects.create(codigo="200", nombre="TUBO", grupo=grupo, unidad="MT")

    def rechaza(self, r, campo, mensaje):
        self.assertEqual(r.status_code, 400, r.content)
        self.assertEqual((r.json()["detail"], list(r.json()["errores"])), (mensaje, [campo]))

    def test_codigo_del_catalogo(self):
        d = {"codigo": "100", "nombre": "Otro", "unidad": "MT"}
        self.rechaza(self.c.post("/api/materiales/", d), "codigo", "Ya existe un elemento con ese código.")
        r = self.c.patch(f"/api/materiales/{self.otro.pk}/", {"codigo": "100"})
        self.rechaza(r, "codigo", "Ya existe un elemento con ese código.")
        # Las demás reglas del código siguen: guardar el suyo no choca, y no pasa de 20 letras
        self.assertEqual(self.c.patch(f"/api/materiales/{self.otro.pk}/", {"codigo": "200"}).status_code, 200)
        self.assertEqual(self.c.post("/api/materiales/", {**d, "codigo": "9" * 21}).status_code, 400)

    def test_nombre_del_cliente(self):
        Cliente.objects.create(nombre="Cliente Uno")
        for nombre in ("Cliente Uno", "cliente uno"):
            r = self.c.post("/api/clientes/", {"nombre": nombre}, format="json")
            self.rechaza(r, "nombre", "Ya existe un cliente con ese nombre.")

    def test_codigo_de_la_unidad(self):
        for codigo in ("MT", " mt "):
            r = self.c.post("/api/unidades/", {"codigo": codigo, "nombre": "Metro"}, format="json")
            self.rechaza(r, "codigo", "Ya existe una unidad con ese código.")


class SinMensajesAutomaticosTests(SimpleTestCase):
    def test_ningun_campo_que_se_escribe_usa_el_mensaje_de_django(self):
        propias = [a.name for a in apps.get_app_configs() if a.path.startswith(str(settings.BASE_DIR / a.name))]
        for app in propias:
            try:
                import_module(f"{app}.serializers")
            except ModuleNotFoundError:
                continue

        def todas(clase):
            for hija in clase.__subclasses__():
                yield hija
                yield from todas(hija)

        revisados = 0
        for clase in {c for c in todas(serializers.ModelSerializer) if c.__module__.split(".")[0] in propias}:
            if clase.__name__ in SOLO_PARA_LEER:
                continue
            for nombre, campo in clase().fields.items():
                if campo.read_only:
                    continue
                revisados += 1
                for v in campo.validators:
                    self.assertNotIn("un/a", str(getattr(v, "message", "")), f"{clase.__name__}.{nombre}")
        self.assertGreater(revisados, 10)
