"""Perfiles y permisos (#19): la matriz, la API por perfil y lo que ve el front."""

from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.test import TestCase
from rest_framework.test import APIClient

from .permisos import ACCIONES, ADMIN, ALMACEN, DIRECTOR, LIDER, OPERATIVO, PERFILES, exigir, perfil_de, puede
from .pruebas import usuario


class MatrizTests(TestCase):
    def test_la_migracion_crea_los_cinco_perfiles(self):
        self.assertEqual(set(Group.objects.values_list("name", flat=True)) & set(PERFILES), set(PERFILES))

    def test_sin_perfil_no_puede_nada(self):
        u = usuario("nadie")
        self.assertIsNone(perfil_de(u))
        self.assertFalse(any(puede(u, a) for a in ACCIONES))

    def test_desactivado_no_puede_nada(self):
        u = usuario("ex", ADMIN, is_active=False)
        self.assertFalse(puede(u, "configuracion.gestionar"))

    def test_superusuario_cuenta_como_administrador(self):
        from django.contrib.auth import get_user_model

        su = get_user_model().objects.create_superuser("su", password="x")
        self.assertEqual(perfil_de(su), ADMIN)

    def test_reglas_de_las_decisiones(self):
        casos = [
            # (acción, perfiles que pueden)
            ("solicitud.crear", {OPERATIVO}),
            ("solicitud.firmar", {LIDER, DIRECTOR}),  # D2; el administrador no firma por otros
            ("remision.preparar", {ALMACEN}),
            ("remision.recibir", {OPERATIVO}),  # D16
            ("remision.pendiente_entrega", {ALMACEN, LIDER}),  # D29
            ("catalogo.gestionar", {LIDER, ADMIN}),  # D17
            ("proyectos.gestionar", {LIDER, ADMIN}),  # D21
            ("usuarios.gestionar", {LIDER, ADMIN}),  # D19
            ("configuracion.gestionar", {ADMIN}),
            ("bitacora.ver", {LIDER, DIRECTOR, ADMIN}),
        ]
        usuarios = {p: usuario(p.lower(), p) for p in PERFILES}
        for accion, esperados in casos:
            for perfil, u in usuarios.items():
                with self.subTest(accion=accion, perfil=perfil):
                    self.assertEqual(puede(u, accion), perfil in esperados)

    def test_no_existe_reasignar(self):
        self.assertFalse([a for a in ACCIONES if "reasign" in a])  # D16

    def test_exigir_corta_con_permission_denied(self):
        with self.assertRaises(PermissionDenied):
            exigir(usuario("op", OPERATIVO), "configuracion.gestionar")

    def test_accion_desconocida_es_un_error_de_programacion(self):
        with self.assertRaises(KeyError):
            puede(usuario("a", ADMIN), "remision.reasignar")


class ApiPorPerfilTests(TestCase):
    """Qué responde la API a cada perfil en las rutas que existen hoy (prototipo)."""

    def cliente(self, perfil):
        c = APIClient()
        c.force_authenticate(usuario(f"u-{perfil.lower()}", perfil))
        return c

    def test_yo_devuelve_perfil_y_permisos(self):
        d = self.cliente(LIDER).get("/api/auth/yo/").json()
        self.assertEqual((d["perfil"], d["perfil_nombre"]), (LIDER, "Líder de servicios"))
        self.assertIn("catalogo.gestionar", d["permisos"])
        self.assertNotIn("configuracion.gestionar", d["permisos"])

    def test_consultar_remisiones_y_panel(self):
        for perfil in PERFILES:
            esperado = 403 if perfil == OPERATIVO else 200
            c = self.cliente(perfil)
            self.assertEqual(
                c.get("/api/despachos/").json()["results"], [], perfil
            )  # el operativo, las suyas (AUD-106)
            # #46: resumen y herramientas son del prototipo y se conservan (fase 2)
            for ruta in ("/api/resumen/", "/api/herramientas/pendientes/"):
                with self.subTest(perfil=perfil, ruta=ruta):
                    self.assertEqual(c.get(ruta).status_code, esperado)

    def test_crear_remision_solo_almacen(self):
        for perfil in PERFILES:
            esperado = 400 if perfil == ALMACEN else 403  # 400 = pasó el permiso y falló la validación
            with self.subTest(perfil=perfil):
                self.assertEqual(self.cliente(perfil).post("/api/despachos/", {}, format="json").status_code, esperado)

    def test_catalogo_lo_leen_todos_y_lo_editan_lider_y_admin(self):
        for perfil in PERFILES:
            c = self.cliente(perfil)
            with self.subTest(perfil=perfil):
                self.assertEqual(c.get("/api/materiales/").status_code, 200)
                esperado = 400 if perfil in (LIDER, ADMIN) else 403
                self.assertEqual(c.post("/api/materiales/", {}, format="json").status_code, esperado)
                self.assertEqual(c.post("/api/catalogo/importar/", {}).status_code, esperado)

    def test_proyectos_los_editan_lider_y_admin(self):
        for perfil in PERFILES:
            esperado = 400 if perfil in (LIDER, ADMIN) else 403
            with self.subTest(perfil=perfil):
                self.assertEqual(self.cliente(perfil).post("/api/proyectos/", {}).status_code, esperado)

    def test_sin_perfil_solo_ve_quien_es(self):
        c = APIClient()
        c.force_authenticate(usuario("nadie"))
        self.assertEqual(c.get("/api/auth/yo/").json()["permisos"], [])
        self.assertEqual(c.get("/api/despachos/").status_code, 403)
