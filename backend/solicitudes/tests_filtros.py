"""Búsqueda y filtros de las listas de solicitudes (#170, §14). Los filtros solo acotan lo que el perfil ya ve (D12)."""

import uuid
from datetime import UTC, datetime
from unittest import mock

from rest_framework.test import APIClient, APITestCase

from catalogo.models import Grupo, Material
from cuentas.permisos import ALMACEN, LIDER, OPERATIVO
from cuentas.pruebas import usuario
from proyectos.models import Cliente
from proyectos.pruebas import proyecto

from .models import Solicitud

E = Solicitud.Estado


class FiltrosSolicitudesTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.op = usuario("op", OPERATIVO, first_name="Oscar")
        cls.op2 = usuario("op2", OPERATIVO, first_name="Olga")
        cls.lider = usuario("lider", LIDER)
        cls.alm = usuario("alm", ALMACEN)
        g = Grupo.objects.create(nombre="G")
        cls.cable = Material.objects.create(codigo="100", nombre="CABLE 12", grupo=g, unidad="MT")
        cls.norte = proyecto("Obra norte", cliente="Cliente Uno")
        cls.sur = proyecto("Obra sur", cliente="Cliente Dos")

    def como(self, u):
        c = APIClient()
        c.force_authenticate(u)
        return c

    def crear(self, u, proy, enviar=True, cuando=None):
        d = {
            "id": str(uuid.uuid4()),
            "proyecto": proy.id,
            "fecha_requerida": "2030-02-01",
            "tipo_material": True,
            "elementos": [{"material": self.cable.id, "cantidad": "2"}],
        }
        with mock.patch("django.utils.timezone.now", return_value=cuando or datetime(2030, 1, 5, 15, tzinfo=UTC)):
            r = self.como(u).post("/api/solicitudes/", d, format="json")
            self.assertEqual(r.status_code, 201, r.content)
            if enviar:
                r = self.como(u).post(f"/api/solicitudes/{d['id']}/enviar/", {"version": 1}, format="json")
                self.assertEqual(r.status_code, 200, r.content)
        return Solicitud.objects.get(pk=d["id"])

    def ids(self, u, consulta):
        r = self.como(u).get("/api/solicitudes/?" + consulta)
        self.assertEqual(r.status_code, 200, r.content)
        return {x["id"] for x in r.json()["results"]}

    def test_un_filtro_que_no_vale_responde_400_con_el_campo(self):
        # Antes: ?proyecto=abc respondía 500 y un estado que no existe, una lista vacía sin decir nada
        casos = {
            "proyecto=abc": "proyecto",
            "cliente=0": "cliente",
            "estado=AUTORIZADA,INVENTADO": "estado",
            "desde=ayer": "desde",
            "desde=2030-02-01&hasta=2030-01-01": "hasta",
            "cotizacion=2": "cotizacion",
            "orden=otra": "orden",
            "mias=si": "mias",
        }
        for consulta, campo in casos.items():
            with self.subTest(consulta):
                r = self.como(self.lider).get("/api/solicitudes/?" + consulta)
                self.assertEqual(r.status_code, 400, r.content)
                self.assertEqual(r.json()["codigo"], "validacion")
                self.assertIn(campo, r.json()["errores"])

    def test_lo_que_ya_mandan_las_pantallas_sigue_valiendo(self):
        s = self.crear(self.op, self.norte)
        for consulta in (
            "mias=1&numero=SOL",
            "estado=en_revision&cotizacion=0",
            "estado=EN_REVISION&orden=requerida&page=1",
        ):
            with self.subTest(consulta):
                usuario_ = self.op if "mias" in consulta else self.lider
                self.assertEqual(self.ids(usuario_, consulta), {str(s.pk)})
        # El detalle no valida filtros de lista
        self.assertEqual(self.como(self.lider).get(f"/api/solicitudes/{s.pk}/?estado=X").status_code, 200)

    def test_por_cliente_el_de_la_copia_o_el_del_proyecto_en_borrador(self):
        enviada = self.crear(self.op, self.norte)
        borrador = self.crear(self.op, self.norte, enviar=False)
        otra = self.crear(self.op2, self.sur)
        uno = self.norte.cliente_id
        self.assertEqual(self.ids(self.lider, f"cliente={uno}"), {str(enviada.pk)})  # el borrador ajeno no se ve
        self.assertEqual(self.ids(self.op, f"mias=1&cliente={uno}"), {str(enviada.pk), str(borrador.pk)})
        self.assertEqual(self.ids(self.lider, f"cliente={self.sur.cliente_id}"), {str(otra.pk)})

    def test_por_fecha_de_creacion_en_dias_de_colombia(self):
        # 10 ene 03:00 UTC es todavía el 9 ene en Colombia
        noche = self.crear(self.op, self.norte, cuando=datetime(2030, 1, 10, 3, tzinfo=UTC))
        dia = self.crear(self.op, self.norte, cuando=datetime(2030, 1, 10, 15, tzinfo=UTC))
        antes = self.crear(self.op, self.norte, cuando=datetime(2030, 1, 2, 15, tzinfo=UTC))
        self.assertEqual(self.ids(self.lider, "desde=2030-01-09&hasta=2030-01-09"), {str(noche.pk)})
        self.assertEqual(self.ids(self.lider, "desde=2030-01-10"), {str(dia.pk)})
        self.assertEqual(self.ids(self.lider, "hasta=2030-01-08"), {str(antes.pk)})

    def test_buscar_encuentra_el_cliente_de_la_copia_aunque_el_proyecto_cambie(self):
        s = self.crear(self.op, self.norte)
        self.norte.cliente = Cliente.objects.create(nombre="Cliente Nuevo")
        self.norte.save()
        self.assertEqual(self.ids(self.lider, "q=cliente uno"), {str(s.pk)})  # la solicitud no cambia de cliente
        self.assertEqual(self.ids(self.lider, "q=oscar"), {str(s.pk)})  # y por solicitante

    def test_los_filtros_no_muestran_lo_que_el_perfil_no_ve(self):
        mia = self.crear(self.op, self.norte)
        ajena = self.crear(self.op2, self.norte)
        borrador_ajeno = self.crear(self.op2, self.sur, enviar=False)
        todo = f"q=obra&proyecto={self.norte.id}&cliente={self.norte.cliente_id}&estado=EN_REVISION"
        # El operativo nunca lista solicitudes ajenas, ni filtrando ni buscando (D1, D12)
        self.assertEqual(self.ids(self.op, todo), {str(mia.pk)})
        self.assertEqual(self.ids(self.op, "q=olga"), set())
        # Almacén solo desde Autorizada; nadie ve el borrador ajeno
        self.assertEqual(self.ids(self.alm, "estado=EN_REVISION"), set())
        self.assertEqual(self.ids(self.lider, "estado=EN_ELABORACION"), set())
        Solicitud.objects.filter(pk=ajena.pk).update(estado=E.AUTORIZADA)
        self.assertEqual(self.ids(self.alm, "q=olga"), {str(ajena.pk)})
        self.assertNotIn(str(borrador_ajeno.pk), self.ids(self.lider, "q=obra"))
