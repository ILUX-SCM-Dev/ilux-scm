import base64
import io
import shutil
import tempfile
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from catalogo.models import Grupo, Material
from configuracion.models import Consecutivo
from cuentas.permisos import ADMIN, ALMACEN, DIRECTOR, LIDER, OPERATIVO
from cuentas.pruebas import usuario
from proyectos.pruebas import proyecto

from .models import Devolucion, Empleado, ItemRemisionPrototipo, RemisionPrototipo

TMP_MEDIA = tempfile.mkdtemp()


def png_b64():
    buf = io.BytesIO()
    img = Image.new("RGB", (200, 80), "white")
    for x in range(20, 180):
        img.putpixel((x, 40), (0, 0, 0))
    img.save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = usuario("adm", ADMIN, first_name="Ana")
        cls.op = usuario("op", ALMACEN, first_name="Omar")  # en el prototipo, almacén crea y firma
        g = Grupo.objects.create(nombre="G")
        cls.cable = Material.objects.create(codigo="100", nombre="CABLE 12", grupo=g, unidad="MT")
        cls.tornillo = Material.objects.create(codigo="200", nombre="TORNILLO", grupo=g, unidad="UNIDAD")
        cls.pala = Material.objects.create(
            codigo="609011-1", nombre="PALA", grupo=g, unidad="UNIDAD", tipo="HERRAMIENTA"
        )
        cls.proy = proyecto("Proyecto A")
        cls.emp = Empleado.objects.create(nombre="Carlos Pérez", cedula="123")

    def nueva(self, **kw):
        return RemisionPrototipo.objects.create(proyecto=self.proy, entregada_por=self.op, recibida_por=self.emp, **kw)


@override_settings(MEDIA_ROOT=TMP_MEDIA)
class ReglasDeNegocioTests(Base):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TMP_MEDIA, ignore_errors=True)

    def firmada(self):
        r = self.nueva()
        ItemRemisionPrototipo.objects.create(remision=r, material=self.tornillo, cantidad=5)
        r.firmar(ContentFile(b"x", name="f.png"), "Carlos", "123")
        return r

    def test_numero_se_asigna_al_firmar_y_es_consecutivo(self):
        r1, r2 = self.firmada(), self.firmada()
        self.assertEqual((r1.numero, r2.numero), (1, 2))
        self.assertEqual(r1.numero_formato, "0001")  # dígitos de la configuración (#22), 4 por defecto
        self.assertIsNone(self.nueva().numero)

    def test_no_se_firma_vacia_ni_sin_nombre(self):
        r = self.nueva()
        with self.assertRaises(ValidationError):
            r.firmar(ContentFile(b"x", name="f.png"), "Carlos", "123")
        ItemRemisionPrototipo.objects.create(remision=r, material=self.tornillo, cantidad=1)
        with self.assertRaises(ValidationError):
            r.firmar(ContentFile(b"x", name="f.png"), "", "")
        # Ningún número gastado: la firma fallida no consume la serie (#22)
        self.assertFalse(Consecutivo.objects.filter(ultimo__gt=0).exists())

    def test_firmada_es_inmutable(self):
        r = self.firmada()
        r.observaciones = "cambio"
        with self.assertRaises(ValidationError):
            r.save()
        with self.assertRaises(ValidationError):
            ItemRemisionPrototipo.objects.create(remision=r, material=self.cable, cantidad=1)
        with self.assertRaises(ValidationError):
            r.items.first().delete()

    def test_anular_con_motivo_y_luego_inmutable(self):
        r = self.firmada()
        with self.assertRaises(ValidationError):
            r.anular(self.admin, "no")
        r.anular(self.admin, "Se entregó el material equivocado")
        self.assertEqual(r.estado, "ANULADA")
        r.refresh_from_db()
        r.observaciones = "x"
        with self.assertRaises(ValidationError):
            r.save()

    def test_no_se_anula_borrador(self):
        with self.assertRaises(ValidationError):
            self.nueva().anular(self.admin, "motivo largo")

    def test_decimales_solo_en_metros_y_kilos(self):
        r = self.nueva()
        ItemRemisionPrototipo.objects.create(remision=r, material=self.cable, cantidad="12.5")
        with self.assertRaises(ValidationError):
            ItemRemisionPrototipo.objects.create(remision=r, material=self.tornillo, cantidad="1.5")

    def test_cantidad_positiva_y_material_unico(self):
        r = self.nueva()
        with self.assertRaises(ValidationError):
            ItemRemisionPrototipo.objects.create(remision=r, material=self.tornillo, cantidad=0)
        ItemRemisionPrototipo.objects.create(remision=r, material=self.tornillo, cantidad=1)
        from django.db import IntegrityError, transaction

        with self.assertRaises(IntegrityError), transaction.atomic():
            ItemRemisionPrototipo.objects.create(remision=r, material=self.tornillo, cantidad=2)


@override_settings(MEDIA_ROOT=TMP_MEDIA)
class SesionTests(Base):
    def test_login_y_yo(self):
        c = APIClient()
        self.assertEqual(
            c.post("/api/auth/login/", {"username": "op", "password": "mala"}, format="json").status_code, 400
        )
        r = c.post("/api/auth/login/", {"username": "op", "password": "x"}, format="json").json()
        self.assertEqual(r["user"]["perfil"], "ALMACEN")
        self.assertNotIn("token", r)  # la sesión va en una cookie HttpOnly, no en la respuesta
        self.assertEqual(c.get("/api/auth/yo/").json()["username"], "op")
        self.assertEqual(APIClient().get("/api/auth/yo/").status_code, 401)


class RetiroDelPrototipoTests(Base):
    """#46: la remisión vieja, sus receptores y la verificación pública ya no existen en la API."""

    def test_ya_no_hay_remision_vieja_ni_verificacion_publica_ni_receptores(self):
        c = APIClient()
        c.force_authenticate(self.admin)
        r = self.nueva()
        self.assertEqual(c.post("/api/remisiones/guardar/", {}, format="json").status_code, 404)
        self.assertEqual(c.get("/api/remisiones/").status_code, 404)
        self.assertEqual(c.get("/api/empleados/").status_code, 404)
        self.assertEqual(APIClient().get(f"/api/verificar/{r.id}/").status_code, 404)  # el QR no da acceso libre
        self.assertNotIn("empleados", c.get("/api/sincronizacion/paquete/").json())


@override_settings(MEDIA_ROOT=TMP_MEDIA)
class FaseDosTests(Base):
    """Herramientas, devoluciones y resumen: la app no los muestra (fase 2), pero el código se conserva y sigue
    funcionando sobre los datos que ya existían."""

    def test_herramientas_y_devoluciones(self):
        r = self.nueva()
        vencida = timezone.localdate() - timedelta(days=2)
        pala = ItemRemisionPrototipo.objects.create(
            remision=r, material=self.pala, cantidad=1, devolver_antes_de=vencida
        )
        tornillo = ItemRemisionPrototipo.objects.create(remision=r, material=self.tornillo, cantidad=3)
        r.firmar(ContentFile(b"x", name="f.png"), "Carlos", "123")
        c = APIClient()
        c.force_authenticate(self.op)
        pend = c.get("/api/herramientas/pendientes/").json()
        self.assertEqual([p["id"] for p in pend], [pala.id])  # el tornillo (material) no se rastrea
        self.assertTrue(pend[0]["vencida"])
        self.assertEqual(c.post(f"/api/items/{pala.id}/devolver/", {}, format="json").status_code, 201)
        self.assertEqual(c.post(f"/api/items/{pala.id}/devolver/", {}, format="json").status_code, 400)
        self.assertEqual(c.post(f"/api/items/{tornillo.id}/devolver/", {}, format="json").status_code, 400)
        self.assertEqual(c.get("/api/herramientas/pendientes/excel/").status_code, 200)
        c.force_authenticate(self.admin)
        self.assertEqual(c.get("/api/resumen/").json()["firmadas_total"], 1)

    def test_piden_sesion_y_perfil(self):
        """AUD-53: que no tengan pantalla no las deja abiertas."""
        r = self.nueva()
        pala = ItemRemisionPrototipo.objects.create(remision=r, material=self.pala, cantidad=1)
        r.firmar(ContentFile(b"x", name="f.png"), "Carlos", "123")
        lecturas = ["/api/resumen/", "/api/herramientas/pendientes/", "/api/herramientas/pendientes/excel/"]
        devolver = f"/api/items/{pala.id}/devolver/"
        perfiles = {p: usuario(f"p_{p.lower()}", p) for p in (OPERATIVO, ALMACEN, LIDER, DIRECTOR, ADMIN)}
        for perfil, u in {None: None, **perfiles}.items():
            c = APIClient()
            if u:
                c.force_authenticate(u)
            lee = 401 if u is None else 403 if perfil == OPERATIVO else 200
            self.assertEqual([c.get(x).status_code for x in lecturas], [lee] * 3, perfil)
            if perfil != ALMACEN:
                self.assertEqual(c.post(devolver, {}, format="json").status_code, 403 if u else 401, perfil)
        self.assertFalse(Devolucion.objects.exists())
        c.force_authenticate(perfiles[ALMACEN])
        self.assertEqual(c.post(devolver, {}, format="json").status_code, 201)
