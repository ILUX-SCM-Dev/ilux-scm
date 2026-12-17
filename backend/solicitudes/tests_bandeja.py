"""Bandeja de almacén (#39): qué ve almacén, en qué orden y con qué datos."""

import uuid

from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient, APITestCase

from catalogo.models import Grupo, Material
from cuentas.permisos import ALMACEN, LIDER, OPERATIVO
from cuentas.pruebas import usuario
from proyectos.pruebas import proyecto
from remisiones.tests import png_b64

from . import servicios
from .models import Solicitud

BANDEJA = "/api/solicitudes/?estado=AUTORIZADA,EN_PROCESO_DESPACHO&orden=requerida"


class BandejaAlmacenTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.op = usuario("op", OPERATIVO)
        cls.lider = usuario("lider", LIDER, first_name="Laura", last_name="Gómez")
        cls.alm = usuario("alm", ALMACEN)
        g = Grupo.objects.create(nombre="G")
        cls.m1 = Material.objects.create(codigo="100", nombre="Cable", grupo=g, unidad="MT")
        cls.m2 = Material.objects.create(codigo="200", nombre="Tubo", grupo=g, unidad="UND")
        cls.p = proyecto("Obra")

    def como(self, u):
        c = APIClient()
        c.force_authenticate(u)
        return c

    def enviada(self, fecha="2030-01-10", n=1):
        c = self.como(self.op)
        sid = str(uuid.uuid4())
        elementos = [{"material": m.id, "cantidad": "2"} for m in (self.m1, self.m2)[:n]]
        c.post(
            "/api/solicitudes/",
            {"id": sid, "proyecto": self.p.id, "fecha_requerida": fecha, "elementos": elementos},
            format="json",
        )
        return c.post(f"/api/solicitudes/{sid}/enviar/", {"version": 1}, format="json").json()

    def autorizada(self, **kw):
        s = self.enviada(**kw)
        return (
            self.como(self.lider)
            .post(
                f"/api/solicitudes/{s['id']}/aprobar-revision/",
                {"version": s["version"], "firma": png_b64()},
                format="json",
            )
            .json()
        )

    def test_solo_autorizadas_y_en_despacho_ordenadas_por_fecha_requerida(self):
        tarde = self.autorizada(fecha="2030-03-01")
        pronto = self.autorizada(fecha="2030-01-05", n=2)
        despacho = self.autorizada(fecha="2030-02-01")
        servicios.iniciar_despacho(Solicitud.objects.get(pk=despacho["id"]), self.alm)
        remisionada = self.autorizada(fecha="2030-01-01")
        sol = Solicitud.objects.get(pk=remisionada["id"])
        servicios.iniciar_despacho(sol, self.alm)
        servicios.marcar_remisionada(Solicitud.objects.get(pk=sol.pk), self.alm)
        self.enviada(fecha="2029-12-01")  # en revisión: almacén no la ve
        r = self.como(self.alm).get(BANDEJA).json()
        self.assertEqual([x["id"] for x in r["results"]], [pronto["id"], despacho["id"], tarde["id"]])
        fila = r["results"][0]
        self.assertEqual(fila["total_elementos"], 2)
        self.assertEqual(fila["firmas"][0]["usuario_nombre"], "Laura Gómez")
        self.assertEqual(fila["firmas"][0]["tipo"], LIDER)
        self.assertNotIn("imagen", fila["firmas"][0])
        self.assertNotIn("firma_url", fila["firmas"][0])

    def test_almacen_no_ve_lo_que_no_esta_autorizado_aunque_lo_pida(self):
        s = self.enviada()
        r = self.como(self.alm).get("/api/solicitudes/?estado=EN_REVISION").json()
        self.assertEqual(r["count"], 0)
        self.assertEqual(self.como(self.alm).get(f"/api/solicitudes/{s['id']}/").status_code, 404)

    def test_busqueda_por_numero(self):
        a = self.autorizada()
        self.autorizada()
        r = self.como(self.alm).get(BANDEJA + "&numero=" + a["numero"][-4:]).json()
        self.assertEqual([x["numero"] for x in r["results"]], [a["numero"]])

    def test_la_bandeja_no_crece_en_consultas_con_mas_solicitudes(self):
        self.autorizada()
        c = self.como(self.alm)
        with CaptureQueriesContext(connection) as una:
            c.get(BANDEJA)
        for _ in range(4):
            self.autorizada(n=2)
        with CaptureQueriesContext(connection) as cinco:
            r = c.get(BANDEJA)
        self.assertEqual(r.json()["count"], 5)
        self.assertEqual(len(cinco), len(una))

    def test_el_detalle_no_trae_los_resumenes_del_listado(self):
        s = self.autorizada()
        d = self.como(self.alm).get(f"/api/solicitudes/{s['id']}/").json()
        self.assertNotIn("firmas", d)
        self.assertNotIn("total_elementos", d)
        self.assertEqual(d["autorizaciones"][0]["usuario_nombre"], "Laura Gómez")
        self.assertNotIn("firma_url", d["autorizaciones"][0])  # almacén no ve la imagen (D1)

    def test_las_listas_paginan_con_orden_explicito(self):
        import warnings

        self.autorizada()
        with warnings.catch_warnings():
            warnings.simplefilter("error")  # UnorderedObjectListWarning sería un error
            for ruta in (BANDEJA, "/api/solicitudes/", "/api/despachos/"):
                self.assertEqual(self.como(self.alm).get(ruta).status_code, 200, ruta)
