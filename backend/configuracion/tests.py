"""Configuración de la empresa y unidades (#63)."""

from io import BytesIO
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from PIL import Image
from rest_framework.test import APIClient

from auditoria.models import Registro
from catalogo.models import Grupo, Material
from cuentas.permisos import ADMIN, ALMACEN, LIDER, OPERATIVO
from cuentas.pruebas import usuario

from .models import Empresa, Unidad, limpiar_memo
from .servicios import contraste


def imagen(formato="PNG", lado=200):
    buf = BytesIO()
    Image.new("RGB", (lado, lado // 3), "orange").save(buf, formato)
    return SimpleUploadedFile(f"logo.{formato.lower()}", buf.getvalue(), content_type=f"image/{formato.lower()}")


class Base(TestCase):
    def setUp(self):
        limpiar_memo()
        self.admin = APIClient()
        self.admin.force_authenticate(usuario("adm", ADMIN))

    def tearDown(self):
        limpiar_memo()

    def cliente(self, perfil):
        c = APIClient()
        c.force_authenticate(usuario(f"u-{perfil.lower()}", perfil))
        return c


class EmpresaTests(Base):
    def test_la_migracion_deja_una_configuracion_generica(self):
        e = Empresa.actual()
        self.assertEqual((e.pk, e.nombre, e.prefijo_solicitud, e.digitos_remision), (1, "Mi empresa", "SOL", 4))
        self.assertFalse(e.tiene_logo)

    def test_cualquiera_con_sesion_la_lee_y_solo_el_admin_la_cambia(self):
        for perfil in (OPERATIVO, ALMACEN, LIDER):
            c = self.cliente(perfil)
            with self.subTest(perfil=perfil):
                self.assertEqual(c.get("/api/configuracion/").status_code, 200)
                self.assertEqual(c.patch("/api/configuracion/", {"nombre": "X", "version": 0}).status_code, 403)
        self.assertEqual(APIClient().get("/api/configuracion/").status_code, 401)

    def test_cambiar_queda_en_la_bitacora_con_antes_y_despues(self):
        r = self.admin.patch(
            "/api/configuracion/",
            {"nombre": "Empresa Demo S.A.S.", "formato_remision_codigo": "OP-X-01", "version": 0},
            format="json",
        )
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["version"], 1)
        reg = Registro.objects.get(accion=Registro.Accion.CONFIGURAR)
        self.assertEqual(reg.cambios["nombre"], ["Mi empresa", "Empresa Demo S.A.S."])
        self.assertEqual(reg.cambios["formato_remision_codigo"], ["", "OP-X-01"])

    def test_version_vieja_da_409(self):
        self.admin.patch("/api/configuracion/", {"nombre": "Uno", "version": 0}, format="json")
        r = self.admin.patch("/api/configuracion/", {"nombre": "Dos", "version": 0}, format="json")
        self.assertEqual(r.status_code, 409)
        self.assertEqual(Empresa.actual().nombre, "Uno")

    def test_validaciones(self):
        casos = [
            {"color_principal": "naranja"},
            {"color_principal": "#1C1B1B"},  # el texto oscuro no se leería encima
            {"prefijo_solicitud": "sol-"},
            {"digitos_remision": 2},
            {"sesion_horas": 48},
        ]
        for datos in casos:
            with self.subTest(datos=datos):
                r = self.admin.patch("/api/configuracion/", {**datos, "version": 0}, format="json")
                self.assertEqual(r.status_code, 400, r.content)
        self.assertEqual(Empresa.actual().version, 0)

    def test_prefijo_en_mayusculas(self):
        self.admin.patch("/api/configuracion/", {"prefijo_solicitud": "req", "version": 0}, format="json")
        self.assertEqual(Empresa.actual().prefijo_solicitud, "REQ")

    def test_contraste(self):
        self.assertGreater(contraste("#F3B600", "#1C1B1B"), 4.5)
        self.assertLess(contraste("#333333", "#1C1B1B"), 4.5)

    def test_datos_publicos_sin_sesion(self):
        d = APIClient().get("/api/configuracion/publica/").json()
        self.assertEqual(set(d), {"nombre", "color_principal", "tiene_logo", "logo", "falta_identidad", "version"})

    def test_dice_que_falta_de_la_identidad(self):
        falta = lambda: APIClient().get("/api/configuracion/publica/").json()["falta_identidad"]  # noqa: E731
        self.assertEqual(falta(), ["nombre", "logo"])
        self.admin.patch("/api/configuracion/", {"nombre": "Empresa Demo", "version": 0}, format="json")
        self.assertEqual(falta(), ["logo"])
        self.admin.put("/api/configuracion/logo/", {"logo": imagen()}, format="multipart")
        self.assertEqual(falta(), [])


class LogoTests(Base):
    def test_subir_ver_y_quitar(self):
        self.assertEqual(APIClient().get("/api/configuracion/logo/").status_code, 404)
        r = self.admin.put("/api/configuracion/logo/", {"logo": imagen()}, format="multipart")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertTrue(r.json()["tiene_logo"])
        g = APIClient().get("/api/configuracion/logo/")  # sin sesión: sale en la pantalla de inicio
        self.assertEqual((g.status_code, g["Content-Type"]), (200, "image/png"))
        self.assertEqual(APIClient().get("/api/configuracion/logo/", HTTP_IF_NONE_MATCH=g["ETag"]).status_code, 304)
        self.assertEqual(self.admin.delete("/api/configuracion/logo/").status_code, 200)
        self.assertFalse(Empresa.actual().tiene_logo)
        self.assertEqual(Registro.objects.filter(accion=Registro.Accion.CONFIGURAR).count(), 2)

    def test_un_logo_distinto_con_la_misma_version_no_se_confunde_con_el_anterior(self):
        """AUD-87: al recrear la base la versión vuelve a empezar y el navegador mostraba el logo viejo."""
        vistos = []
        for lado in (200, 300):
            self.admin.put("/api/configuracion/logo/", {"logo": imagen(lado=lado)}, format="multipart")
            Empresa.objects.update(version=1)
            r = APIClient().get("/api/configuracion/logo/")
            vistos.append((APIClient().get("/api/configuracion/publica/").json()["logo"], r["ETag"]))
        self.assertNotEqual(vistos[0][0], vistos[1][0])
        r = APIClient().get("/api/configuracion/logo/", HTTP_IF_NONE_MATCH=vistos[0][1])
        self.assertEqual(r.status_code, 200)

    def test_rechaza_lo_que_no_es_imagen_o_es_muy_grande(self):
        falso = SimpleUploadedFile("logo.png", b"<svg onload=alert(1)>", content_type="image/png")
        self.assertEqual(self.admin.put("/api/configuracion/logo/", {"logo": falso}).status_code, 400)
        self.assertEqual(self.admin.put("/api/configuracion/logo/", {"logo": imagen("GIF")}).status_code, 400)
        self.assertEqual(self.admin.put("/api/configuracion/logo/", {"logo": imagen(lado=2400)}).status_code, 400)
        self.assertFalse(Empresa.actual().tiene_logo)

    def test_solo_el_admin_lo_cambia(self):
        c = self.cliente(LIDER)
        self.assertEqual(c.put("/api/configuracion/logo/", {"logo": imagen()}).status_code, 403)
        self.assertEqual(APIClient().delete("/api/configuracion/logo/").status_code, 401)

    def test_el_pdf_usa_nombre_y_logo_de_la_empresa(self):
        from remisiones import documentos

        self.admin.patch("/api/configuracion/", {"nombre": "Empresa Demo", "version": 0}, format="json")
        self.admin.put("/api/configuracion/logo/", {"logo": imagen()}, format="multipart")
        rem = mock.MagicMock()
        with (
            mock.patch.object(documentos, "vista", return_value=VISTA),
            mock.patch.object(documentos, "url_qr", return_value="x"),
        ):
            pdf = documentos.generar_pdf(rem, oficial=True)
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertIn(b"Empresa Demo", pdf)  # autor del documento


VISTA = {
    "numero_texto": "0001",
    "version": 1,
    "vigente": True,
    "origen": "generada",
    "proyecto": {"codigo": "", "nombre": "P"},
    "cliente": None,
    "solicitud": {"numero": "SOL-2030-0001"},
    "solicitante": "Oscar",
    "generada_en": None,
    "generada_por": "Andrés",
    "elementos": [],
}


class UnidadesTests(Base):
    def test_la_migracion_trae_las_unidades_del_catalogo(self):
        self.assertTrue({"UNIDAD", "MT", "KG"} <= set(Unidad.objects.values_list("codigo", flat=True)))
        self.assertTrue(Unidad.objects.get(codigo="MT").admite_decimales)

    def test_crear_unidad_y_usarla_en_el_catalogo(self):
        r = self.admin.post(
            "/api/unidades/", {"codigo": "cj", "nombre": "Caja", "admite_decimales": False}, format="json"
        )
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["codigo"], "CJ")
        lider = self.cliente(LIDER)
        m = lider.post("/api/materiales/", {"codigo": "Z1", "nombre": "guantes", "unidad": "CJ", "tipo": "MATERIAL"})
        self.assertEqual(m.status_code, 201, m.content)
        malo = lider.post("/api/materiales/", {"codigo": "Z2", "nombre": "x", "unidad": "LITRO", "tipo": "MATERIAL"})
        self.assertEqual(malo.status_code, 400)

    def test_decimales_segun_la_unidad(self):
        g = Grupo.objects.create(nombre="G")
        m = Material.objects.create(codigo="1", nombre="A", grupo=g, unidad="TR")
        self.assertFalse(m.admite_decimales)
        tr = Unidad.objects.get(codigo="TR")
        self.admin.patch(f"/api/unidades/{tr.id}/", {"admite_decimales": True}, format="json")
        self.assertTrue(Material.objects.get(pk=m.pk).admite_decimales)

    def test_un_item_con_una_unidad_desconocida_dice_donde_se_crea(self):
        g = Grupo.objects.create(nombre="G")
        datos = {"codigo": "9", "nombre": "A", "grupo": g.id, "unidad": "NOHAY", "tipo": "MATERIAL"}
        r = self.cliente(LIDER).post("/api/materiales/", datos)
        self.assertContains(r, "Gestión › Unidades", status_code=400)  # AUD-143: decía «Configuración»
        self.assertContains(r, "pídesela al administrador", status_code=400)

    def test_no_se_desactiva_una_unidad_en_uso_y_el_codigo_no_cambia(self):
        g = Grupo.objects.create(nombre="G")
        Material.objects.create(codigo="1", nombre="A", grupo=g, unidad="KG")
        kg = Unidad.objects.get(codigo="KG")
        r = self.admin.patch(f"/api/unidades/{kg.id}/", {"activa": False})
        self.assertContains(r, "hay 1 ítem activo del catálogo", status_code=400)  # AUD-142: y qué hacer
        self.assertContains(r, "Primero cámbiales la unidad", status_code=400)
        self.admin.patch(f"/api/unidades/{kg.id}/", {"codigo": "KILO", "nombre": "Kilo"})
        kg.refresh_from_db()
        self.assertEqual((kg.codigo, kg.nombre), ("KG", "Kilo"))

    def test_solo_el_admin_gestiona_unidades(self):
        c = self.cliente(LIDER)
        self.assertEqual(c.get("/api/unidades/").status_code, 200)
        self.assertEqual(c.post("/api/unidades/", {"codigo": "X", "nombre": "X"}).status_code, 403)
