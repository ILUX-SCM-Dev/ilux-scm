"""Panel de usuarios (#20)."""

from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from auditoria.models import Registro

from .gestion import clave_temporal
from .permisos import ADMIN, ALMACEN, DIRECTOR, LIDER, OPERATIVO, perfil_de
from .pruebas import usuario

User = get_user_model()


class Base(TestCase):
    def setUp(self):
        cache.clear()
        self.admin_u = usuario("adm", ADMIN)
        self.lider_u = usuario("lid", LIDER)
        self.admin = self.cliente(self.admin_u)
        self.lider = self.cliente(self.lider_u)

    def cliente(self, u):
        c = APIClient()
        c.force_authenticate(u)
        return c

    def crear(self, c, perfil=OPERATIVO, username="ana.perez"):
        return c.post(
            "/api/usuarios/",
            {"username": username, "first_name": "Ana", "last_name": "Pérez", "perfil": perfil},
            format="json",
        )


class CrearTests(Base):
    def test_la_lider_crea_un_operativo_con_clave_temporal(self):
        r = self.crear(self.lider)
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()
        self.assertEqual((d["username"], d["perfil"]), ("ana.perez", OPERATIVO))
        u = User.objects.get(username="ana.perez")
        self.assertTrue(u.check_password(d["clave_temporal"]))
        self.assertTrue(u.ficha.debe_cambiar_clave)
        reg = Registro.objects.get(accion=Registro.Accion.CREAR, modelo="auth.User")
        self.assertEqual(reg.usuario, self.lider_u)
        self.assertNotIn(d["clave_temporal"], str(reg.cambios))  # la clave nunca va a la bitácora

    def test_validaciones(self):
        self.crear(self.admin)
        for datos in ({"username": "Ana Perez"}, {"username": "ANA.PEREZ"}, {"username": "ab"}, {"perfil": "JEFE"}):
            with self.subTest(datos=datos):
                cuerpo = {"username": "nuevo", "first_name": "N", "perfil": OPERATIVO, **datos}
                self.assertEqual(self.admin.post("/api/usuarios/", cuerpo, format="json").status_code, 400)

    def test_la_lider_no_crea_lideres_ni_administradores(self):
        for perfil in (LIDER, ADMIN):
            with self.subTest(perfil=perfil):
                self.assertEqual(self.crear(self.lider, perfil, f"x-{perfil.lower()}").status_code, 403)
        self.assertEqual(self.crear(self.admin, LIDER, "otra.lider").status_code, 201)

    def test_otros_perfiles_no_entran_al_panel(self):
        for perfil in (OPERATIVO, ALMACEN, DIRECTOR):
            c = self.cliente(usuario(f"u-{perfil.lower()}", perfil))
            with self.subTest(perfil=perfil):
                self.assertEqual(c.get("/api/usuarios/").status_code, 403)
                self.assertEqual(self.crear(c).status_code, 403)

    def test_clave_temporal_cumple_las_reglas(self):
        from django.contrib.auth.password_validation import validate_password

        for _ in range(20):
            validate_password(clave_temporal())


class EditarTests(Base):
    def setUp(self):
        super().setUp()
        self.op = usuario("op", OPERATIVO, first_name="Omar")

    def test_cambiar_nombre_y_perfil_queda_en_la_bitacora(self):
        r = self.admin.patch(f"/api/usuarios/{self.op.id}/", {"first_name": "Omar A.", "perfil": ALMACEN})
        self.assertEqual(r.status_code, 200, r.content)
        self.op.refresh_from_db()
        self.assertEqual(perfil_de(User.objects.get(pk=self.op.pk)), ALMACEN)
        reg = Registro.objects.get(accion=Registro.Accion.MODIFICAR, objeto_id=str(self.op.pk))
        self.assertEqual(reg.cambios["perfil"], [OPERATIVO, ALMACEN])
        self.assertEqual(reg.cambios["first_name"], ["Omar", "Omar A."])

    def test_la_lider_no_toca_administradores_ni_sube_perfiles(self):
        self.assertEqual(self.lider.patch(f"/api/usuarios/{self.admin_u.id}/", {"first_name": "X"}).status_code, 403)
        self.assertEqual(self.lider.patch(f"/api/usuarios/{self.op.id}/", {"perfil": LIDER}).status_code, 403)
        self.assertEqual(self.lider.post(f"/api/usuarios/{self.admin_u.id}/desactivar/").status_code, 403)

    def test_nadie_se_cambia_su_propio_perfil(self):
        self.assertEqual(self.admin.patch(f"/api/usuarios/{self.admin_u.id}/", {"perfil": LIDER}).status_code, 400)


class EstadoTests(Base):
    def test_desactivar_cierra_la_sesion_y_no_deja_entrar(self):
        op = usuario("op", OPERATIVO, password="Clave-de-prueba-2026")
        c = APIClient()
        c.post("/api/auth/login/", {"username": "op", "password": "Clave-de-prueba-2026"}, format="json")
        self.assertEqual(c.get("/api/auth/yo/").status_code, 200)
        self.assertEqual(Session.objects.count(), 1)
        self.assertEqual(self.admin.post(f"/api/usuarios/{op.id}/desactivar/").status_code, 200)
        self.assertEqual(Session.objects.count(), 0)
        self.assertEqual(c.get("/api/auth/yo/").status_code, 401)
        r = APIClient().post("/api/auth/login/", {"username": "op", "password": "Clave-de-prueba-2026"}, format="json")
        self.assertEqual(r.status_code, 400)
        # El historial se conserva y se puede volver a activar
        self.assertTrue(User.objects.filter(pk=op.pk).exists())
        self.assertEqual(self.admin.post(f"/api/usuarios/{op.id}/activar/").json()["activo"], True)

    def test_no_se_desactiva_a_si_mismo_ni_al_ultimo_admin(self):
        self.assertEqual(self.admin.post(f"/api/usuarios/{self.admin_u.id}/desactivar/").status_code, 400)
        otro_admin = usuario("adm2", ADMIN)
        c = self.cliente(otro_admin)
        self.assertEqual(c.post(f"/api/usuarios/{self.admin_u.id}/desactivar/").status_code, 200)
        # Ahora adm2 es el único administrador activo: no se lo puede quitar
        from .gestion import _quedaria_sin_admin

        self.assertTrue(_quedaria_sin_admin(otro_admin))
        self.assertEqual(c.post(f"/api/usuarios/{otro_admin.id}/desactivar/").status_code, 400)
        self.assertEqual(c.patch(f"/api/usuarios/{otro_admin.id}/", {"perfil": LIDER}).status_code, 400)


class ClaveTests(Base):
    def test_restablecer_y_obligar_a_cambiarla(self):
        op = usuario("op", OPERATIVO, password="Clave-de-prueba-2026")
        clave = self.lider.post(f"/api/usuarios/{op.id}/restablecer-clave/").json()["clave_temporal"]
        self.assertTrue(Registro.objects.filter(detalle="Restableció la contraseña").exists())

        c = APIClient()
        r = c.post("/api/auth/login/", {"username": "op", "password": clave}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["user"]["debe_cambiar_clave"])
        # Con clave temporal solo puede usar /api/auth/
        bloqueado = c.get("/api/materiales/")
        self.assertEqual((bloqueado.status_code, bloqueado.json()["codigo"]), (403, "cambiar_clave"))
        self.assertEqual(c.get("/api/auth/yo/").status_code, 200)

        malo = c.post("/api/auth/cambiar-clave/", {"actual": clave, "nueva": "123"}, format="json")
        self.assertEqual(malo.status_code, 400)
        r = c.post("/api/auth/cambiar-clave/", {"actual": clave, "nueva": "Mi-clave-nueva-2027"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertFalse(r.json()["user"]["debe_cambiar_clave"])
        self.assertEqual(c.get("/api/materiales/").status_code, 200)  # la sesión siguió abierta

    def test_cambiar_mi_clave_exige_la_actual(self):
        op = usuario("op", OPERATIVO, password="Clave-de-prueba-2026")
        c = self.cliente(op)
        r = c.post("/api/auth/cambiar-clave/", {"actual": "otra", "nueva": "Mi-clave-nueva-2027"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_la_lider_no_restablece_la_clave_del_admin(self):
        self.assertEqual(self.lider.post(f"/api/usuarios/{self.admin_u.id}/restablecer-clave/").status_code, 403)


class EliminarTests(Base):
    """Ajustes 18 dic: se elimina solo el usuario creado por error que nunca se usó; con historial, se desactiva."""

    def test_eliminar_uno_sin_historial(self):
        uid = self.crear(self.admin).json()["id"]
        fila = next(u for u in self.admin.get("/api/usuarios/").json() if u["id"] == uid)
        self.assertTrue(fila["eliminable"])
        self.assertEqual(self.admin.delete(f"/api/usuarios/{uid}/").status_code, 204)
        self.assertFalse(User.objects.filter(pk=uid).exists())
        reg = Registro.objects.get(accion=Registro.Accion.ELIMINAR, objeto_id=str(uid))
        self.assertEqual(reg.cambios["username"], "ana.perez")

    def test_con_historial_no_se_elimina(self):
        uid = self.crear(self.admin).json()["id"]
        u = User.objects.get(pk=uid)
        Registro.objects.create(usuario=u, accion=Registro.Accion.INICIAR_SESION)  # ya entró
        fila = next(x for x in self.admin.get("/api/usuarios/").json() if x["id"] == uid)
        self.assertFalse(fila["eliminable"])
        r = self.admin.delete(f"/api/usuarios/{uid}/")
        self.assertEqual((r.status_code, r.json()["codigo"]), (409, "con_historial"))
        self.assertTrue(User.objects.filter(pk=uid).exists())

    def test_reglas(self):
        self.assertEqual(self.admin.delete(f"/api/usuarios/{self.admin_u.id}/").status_code, 400)  # a sí mismo
        otro_admin = usuario("adm2", ADMIN)
        self.assertEqual(self.lider.delete(f"/api/usuarios/{otro_admin.id}/").status_code, 403)
        op = usuario("op9", OPERATIVO)
        self.assertEqual(self.cliente(op).delete(f"/api/usuarios/{self.lider_u.id}/").status_code, 403)


class CedulaTests(Base):
    """Ajustes 18 dic (reemplaza Q7): cédula opcional al crear; queda como receptor del prototipo."""

    def crear_con(self, cedula, username="ana.perez"):
        return self.admin.post(
            "/api/usuarios/",
            {"username": username, "first_name": "Ana", "last_name": "Pérez", "perfil": OPERATIVO, "cedula": cedula},
            format="json",
        )

    def test_con_cedula_queda_como_receptor_y_la_bitacora_la_enmascara(self):
        from remisiones.models import Empleado

        r = self.crear_con("1.000.000.123")  # sintética
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["cedula"], "1000000123")
        e = Empleado.objects.get(cedula="1000000123")
        self.assertEqual((e.nombre, e.activo), ("Ana Pérez", True))
        reg = Registro.objects.get(accion=Registro.Accion.CREAR, objeto_id=str(r.json()["id"]))
        self.assertEqual(reg.cambios["cedula"], "••••0123")
        self.assertNotIn("1000000123", str(reg.cambios))
        # Desactivar el usuario lo quita de los receptores; activarlo lo devuelve
        self.admin.post(f"/api/usuarios/{r.json()['id']}/desactivar/")
        e.refresh_from_db()
        self.assertFalse(e.activo)
        self.admin.post(f"/api/usuarios/{r.json()['id']}/activar/")
        e.refresh_from_db()
        self.assertTrue(e.activo)

    def test_reutiliza_el_receptor_que_ya_existia_y_no_repite_cedulas(self):
        from remisiones.models import Empleado

        Empleado.objects.create(nombre="Ana P", cedula="1000000123")
        self.assertEqual(self.crear_con("1000000123").status_code, 201)
        self.assertEqual(Empleado.objects.filter(cedula="1000000123").count(), 1)
        r = self.crear_con("1000000123", username="otra.ana")
        self.assertEqual(r.status_code, 400)
        self.assertIn("otro usuario", str(r.json()))
        self.assertEqual(self.crear_con("12ab", username="otra.ana").status_code, 400)

    def test_sin_cedula_sigue_funcionando_y_editar_la_cambia(self):
        from remisiones.models import Empleado

        r = self.crear_con("")
        self.assertEqual(r.status_code, 201)
        uid = r.json()["id"]
        self.assertEqual(r.json()["cedula"], "")
        self.admin.patch(f"/api/usuarios/{uid}/", {"cedula": "1000000777"}, format="json")
        self.assertTrue(Empleado.objects.filter(cedula="1000000777", activo=True).exists())
        self.admin.patch(f"/api/usuarios/{uid}/", {"cedula": "1000000888"}, format="json")
        self.assertFalse(Empleado.objects.get(cedula="1000000777").activo)  # la anterior deja de ofrecerse
        reg = Registro.objects.filter(accion=Registro.Accion.MODIFICAR, objeto_id=str(uid)).order_by("pk").last()
        self.assertEqual(reg.cambios["cedula"], ["••••0777", "••••0888"])
