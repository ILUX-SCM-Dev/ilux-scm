"""Proyectos y clientes (#65, D21)."""

from unittest import mock

from rest_framework.test import APIClient, APITestCase

from auditoria.models import Registro
from cuentas.permisos import ADMIN, ALMACEN, LIDER, OPERATIVO
from cuentas.pruebas import usuario
from solicitudes.models import Solicitud

from .models import Cliente, Proyecto
from .pruebas import proyecto


class ProyectosTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.lider = usuario("lider", LIDER)
        cls.admin = usuario("adm", ADMIN)
        cls.op = usuario("op", OPERATIVO)
        cls.alm = usuario("alm", ALMACEN)
        cls.cli = Cliente.objects.create(nombre="Cliente Uno", nit="900")

    def como(self, u):
        c = APIClient()
        c.force_authenticate(u)
        return c

    def test_la_lider_crea_cliente_y_proyecto_con_bitacora(self):
        c = self.como(self.lider)
        r = c.post("/api/clientes/", {"nombre": "  Cliente   Dos ", "nit": " 901 "}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual((r.json()["nombre"], r.json()["nit"]), ("Cliente Dos", "901"))
        r = c.post("/api/proyectos/", {"nombre": "Obra norte", "codigo": "P-10", "cliente": self.cli.id}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()
        self.assertEqual(d["cliente_nombre"], "Cliente Uno")
        self.assertEqual(d["creado_por_nombre"], "lider")
        self.assertTrue(d["activo"])
        p = Proyecto.objects.get(pk=d["id"])
        self.assertEqual(p.creado_por, self.lider)
        self.assertTrue(Registro.objects.filter(accion=Registro.Accion.CREAR, objeto_id=str(p.pk)).exists())

    def test_admin_tambien_gestiona_los_demas_solo_consultan(self):
        self.assertEqual(self.como(self.admin).post("/api/clientes/", {"nombre": "C3"}, format="json").status_code, 201)
        for u in (self.op, self.alm):
            c = self.como(u)
            self.assertEqual(c.post("/api/clientes/", {"nombre": "C4"}, format="json").status_code, 403)
            r = c.post("/api/proyectos/", {"nombre": "X", "cliente": self.cli.id}, format="json")
            self.assertEqual(r.status_code, 403)
            self.assertEqual(c.get("/api/proyectos/").status_code, 200)
        self.assertEqual(APIClient().get("/api/proyectos/").status_code, 401)

    def test_servicio_exige_permiso_aunque_no_pase_por_la_api(self):
        from django.core.exceptions import PermissionDenied

        from . import servicios
        from .serializers import ClienteSerializer

        s = ClienteSerializer(data={"nombre": "Directo"})
        s.is_valid(raise_exception=True)
        with self.assertRaises(PermissionDenied):
            servicios.guardar(self.op, s)
        self.assertFalse(Cliente.objects.filter(nombre="Directo").exists())

    def test_nombres_y_numeros_no_se_repiten(self):
        c = self.como(self.lider)
        proyecto("Obra", cliente="Cliente Uno", codigo="P-1")
        self.assertEqual(c.post("/api/clientes/", {"nombre": "cliente uno"}, format="json").status_code, 400)
        r = c.post("/api/proyectos/", {"nombre": "obra", "cliente": self.cli.id}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("nombre", r.json()["errores"])
        otro = Cliente.objects.create(nombre="Otro")
        # El mismo nombre con otro cliente sí se puede, pero no el mismo número
        self.assertEqual(
            c.post("/api/proyectos/", {"nombre": "Obra", "cliente": otro.id}, format="json").status_code, 201
        )
        r = c.post("/api/proyectos/", {"nombre": "Obra 2", "codigo": "p-1", "cliente": otro.id}, format="json")
        self.assertIn("codigo", r.json()["errores"])
        # Varios proyectos sin número no chocan
        self.assertEqual(
            c.post("/api/proyectos/", {"nombre": "Obra 3", "cliente": otro.id}, format="json").status_code, 201
        )

    def test_archivar_en_vez_de_borrar(self):
        p = proyecto("Obra vieja", cliente="Cliente Uno")
        c = self.como(self.lider)
        # Con historial no se elimina (18 dic: solo lo que nada usa); el cliente tiene un proyecto
        self.assertEqual(c.delete(f"/api/clientes/{self.cli.id}/").json()["codigo"], "con_historial")
        r = c.patch(f"/api/proyectos/{p.id}/", {"archivado": True, "version": 1}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertNotIn(p.id, [x["id"] for x in c.get("/api/proyectos/").json()])
        self.assertIn(p.id, [x["id"] for x in c.get("/api/proyectos/?archivado=1").json()])
        self.assertIn(p.id, [x["id"] for x in c.get("/api/proyectos/?todos=1").json()])
        reg = Registro.objects.filter(accion=Registro.Accion.MODIFICAR, objeto_id=str(p.pk)).get()
        self.assertIn("archivado", reg.cambios)

    def test_cliente_con_proyectos_activos_no_se_archiva(self):
        p = proyecto("Activo", cliente="Cliente Uno")
        c = self.como(self.lider)
        r = c.patch(f"/api/clientes/{self.cli.id}/", {"archivado": True, "version": 1}, format="json")
        self.assertEqual(r.status_code, 400)
        self.cli.refresh_from_db()
        self.assertFalse(self.cli.archivado)
        Proyecto.objects.filter(pk=p.pk).update(archivado=True)
        r = c.patch(f"/api/clientes/{self.cli.id}/", {"archivado": True, "version": 1}, format="json")
        self.assertEqual(r.status_code, 200)
        # Con el cliente archivado no se crean ni se reactivan proyectos suyos
        r = c.post("/api/proyectos/", {"nombre": "Nuevo", "cliente": self.cli.id}, format="json")
        self.assertEqual(r.status_code, 400)
        r = c.patch(f"/api/proyectos/{p.id}/", {"archivado": False, "version": 1}, format="json")
        self.assertEqual(r.status_code, 400)
        p.refresh_from_db()
        self.assertTrue(p.archivado)

    def test_busqueda_por_nombre_numero_o_cliente(self):
        proyecto("Subestación Sabaneta", cliente="Energía SA", codigo="S-77")
        proyecto("Cableado oficinas", cliente="Cliente Uno")
        c = self.como(self.op)
        nombres = lambda q: [x["nombre"] for x in c.get("/api/proyectos/", {"q": q}).json()]  # noqa: E731
        self.assertEqual(nombres("sabaneta"), ["Subestación Sabaneta"])
        self.assertEqual(nombres("s-77"), ["Subestación Sabaneta"])
        self.assertEqual(nombres("energía"), ["Subestación Sabaneta"])
        self.assertEqual(nombres("zzz"), [])
        r = c.get("/api/clientes/", {"q": "uno"}).json()
        self.assertEqual([(x["nombre"], x["proyectos_activos"]) for x in r], [("Cliente Uno", 1)])

    def test_cada_cambio_avisa_en_vivo_y_sin_cambios_no(self):
        c = self.como(self.lider)
        with mock.patch("proyectos.servicios.publicar") as pub:
            r = c.post("/api/proyectos/", {"nombre": "Obra", "cliente": self.cli.id}, format="json")
            pub.assert_called_once_with("proyectos.cambio", "*", todos=True)
            pub.reset_mock()
            c.patch(f"/api/proyectos/{r.json()['id']}/", {"nombre": "Obra", "version": 1}, format="json")
            pub.assert_not_called()

    def test_paquete_sin_conexion_lleva_los_activos_con_su_cliente(self):
        proyecto("Activo", cliente="Cliente Uno", codigo="A-1")
        proyecto("Viejo", cliente="Cliente Uno", archivado=True)
        d = self.como(self.op).get("/api/sincronizacion/paquete/").json()
        self.assertEqual(
            d["proyectos"],
            [
                {
                    "id": Proyecto.objects.get(nombre="Activo").id,
                    "nombre": "Activo",
                    "codigo": "A-1",
                    "cliente": self.cli.id,
                    "cliente_nombre": "Cliente Uno",
                }
            ],
        )
        self.assertEqual(d["clientes"], [{"id": self.cli.id, "nombre": "Cliente Uno"}])

    def test_una_remision_no_acepta_un_proyecto_archivado(self):
        from rest_framework.exceptions import ValidationError

        from remisiones.serializers import GuardarRemisionSerializer

        campo = GuardarRemisionSerializer().fields["proyecto"]
        activo = proyecto("Activo", cliente="Cliente Uno")
        viejo = proyecto("Viejo", cliente="Cliente Uno", archivado=True)
        self.assertEqual(campo.to_internal_value(activo.id), activo)
        with self.assertRaises(ValidationError):
            campo.to_internal_value(viejo.id)

    def test_proyecto_con_historial_no_se_puede_borrar_en_la_base(self):
        from django.db.models import ProtectedError

        from remisiones.models import Empleado, RemisionPrototipo

        p = proyecto("Con remisión", cliente="Cliente Uno")
        RemisionPrototipo.objects.create(
            proyecto=p, entregada_por=self.op, recibida_por=Empleado.objects.create(nombre="E", cedula="1")
        )
        with self.assertRaises(ProtectedError):
            p.delete()

    def test_eliminar_solo_lo_que_nada_usa(self):
        """Ajustes 18 dic: un proyecto o cliente creado por error se elimina; uno usado se archiva."""
        c = self.como(self.lider)
        cli = Cliente.objects.create(nombre="Cliente por error")
        nuevo = proyecto("Obra por error", cliente="Cliente por error")
        self.assertEqual(self.como(self.op).delete(f"/api/proyectos/{nuevo.id}/").status_code, 403)
        self.assertEqual(c.delete(f"/api/clientes/{cli.id}/").status_code, 409)  # tiene un proyecto
        self.assertEqual(c.delete(f"/api/proyectos/{nuevo.id}/").status_code, 204)
        self.assertEqual(c.delete(f"/api/clientes/{cli.id}/").status_code, 204)
        self.assertFalse(Proyecto.objects.filter(pk=nuevo.pk).exists())
        reg = Registro.objects.get(accion=Registro.Accion.ELIMINAR, objeto_id=str(nuevo.pk))
        self.assertEqual(reg.cambios["nombre"], "Obra por error")
        # Usado en una solicitud: no se elimina
        usado = proyecto("Obra usada", cliente="Cliente Uno")
        Solicitud.objects.create(proyecto=usado, solicitante=self.op)
        r = c.delete(f"/api/proyectos/{usado.id}/")
        self.assertEqual((r.status_code, r.json()["codigo"]), (409, "con_historial"))
        self.assertIn("Archívalo", r.json()["detail"])
        self.assertTrue(Proyecto.objects.filter(pk=usado.pk).exists())
