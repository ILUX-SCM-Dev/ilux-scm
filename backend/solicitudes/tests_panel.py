"""Panel de la líder (#33): quién lo ve, qué trae cada registro, filtros, búsqueda por número y consultas."""

import uuid

from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient, APITestCase

from catalogo.models import Grupo, Material
from cuentas.permisos import ADMIN, ALMACEN, DIRECTOR, LIDER, OPERATIVO
from cuentas.pruebas import usuario
from proyectos.pruebas import proyecto


class PanelTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.op = usuario("op", OPERATIVO, first_name="Oscar")
        cls.lider = usuario("lider", LIDER)
        cls.dir = usuario("dir", DIRECTOR)
        cls.admin = usuario("adm", ADMIN)
        cls.alm = usuario("alm", ALMACEN)
        g = Grupo.objects.create(nombre="G")
        cls.m = Material.objects.create(codigo="1", nombre="X", grupo=g, unidad="MT")
        cls.p = proyecto("Obra norte", cliente="Cliente Demo")

    def como(self, u):
        c = APIClient()
        c.force_authenticate(u)
        return c

    def enviada(self, **kw):
        c = self.como(self.op)
        sid = str(uuid.uuid4())
        datos = {
            "id": sid,
            "proyecto": self.p.id,
            "fecha_requerida": "2030-01-10",
            "numero_servicio": 777,
            "elementos": [{"material": self.m.id, "cantidad": "1"}],
            **kw,
        }
        c.post("/api/solicitudes/", datos, format="json")
        return c.post(f"/api/solicitudes/{sid}/enviar/", {"version": 1}, format="json").json()

    def test_cada_registro_trae_lo_del_formato(self):
        s = self.enviada(tipo_cotizacion=True)
        fila = self.como(self.lider).get("/api/solicitudes/").json()["results"][0]
        self.assertEqual(
            {
                k: fila[k]
                for k in (
                    "numero",
                    "proyecto_nombre",
                    "cliente_nombre",
                    "solicitante_nombre",
                    "numero_servicio",
                    "estado",
                    "tipo_cotizacion",
                )
            },
            {
                "numero": s["numero"],
                "proyecto_nombre": "Obra norte",
                "cliente_nombre": "Cliente Demo",
                "solicitante_nombre": "Oscar",
                "numero_servicio": 777,
                "estado": "EN_REVISION",
                "tipo_cotizacion": True,
            },
        )
        self.assertTrue(fila["creada_en"])

    def test_lo_ven_la_lider_el_director_y_el_admin(self):
        self.enviada()
        for u in (self.lider, self.dir, self.admin):
            self.assertEqual(self.como(u).get("/api/solicitudes/").json()["count"], 1, u.username)
        self.assertEqual(self.como(self.alm).get("/api/solicitudes/").json()["count"], 0)
        self.assertEqual(self.como(usuario("op2", OPERATIVO)).get("/api/solicitudes/").json()["count"], 0)

    def test_filtro_por_estado_cotizacion_y_busqueda_por_numero(self):
        a = self.enviada()
        b = self.enviada(tipo_cotizacion=True)
        c = self.como(self.lider)
        ids = lambda q: {x["id"] for x in c.get("/api/solicitudes/", q).json()["results"]}  # noqa: E731
        self.assertEqual(ids({"estado": "EN_REVISION,PENDIENTE_AUTORIZACION"}), {a["id"], b["id"]})
        self.assertEqual(ids({"estado": "AUTORIZADA"}), set())
        self.assertEqual(ids({"cotizacion": "1"}), {b["id"]})
        self.assertEqual(ids({"cotizacion": "0"}), {a["id"]})
        self.assertEqual(ids({"numero": b["numero"][-4:]}), {b["id"]})

    def test_el_listado_no_crece_en_consultas_con_mas_solicitudes(self):
        self.enviada()
        c = self.como(self.lider)
        with CaptureQueriesContext(connection) as uno:
            c.get("/api/solicitudes/")
        for _ in range(5):
            self.enviada()
        with CaptureQueriesContext(connection) as seis:
            r = c.get("/api/solicitudes/")
        self.assertEqual(r.json()["count"], 6)
        self.assertEqual(len(seis), len(uno))
