"""Búsqueda y filtros del historial de remisiones y recepciones (#171, §14). Datos sintéticos."""

from datetime import UTC, datetime

from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APITestCase

from configuracion.models import Empresa
from cuentas.permisos import OPERATIVO
from cuentas.pruebas import usuario
from proyectos.pruebas import proyecto
from recepcion.models import Recepcion
from recepcion.tests_soporte import Recibida


class FiltrosDespachosTests(Recibida, APITestCase):
    def setUp(self):
        super().setUp()
        self.op3 = usuario("op3", OPERATIVO, first_name="Bruno", last_name="Mesa")

    def recibida_por(self, u, proy=None):
        if proy:
            self.p = proy  # la solicitud (y así la remisión) es de ese proyecto y su cliente (D21)
        _, d = self.despachada()
        q = self.escanear(d, u).json()
        res, cuerpo = self.recibir(q, u=u)
        self.assertEqual(res.status_code, 201, res.content)
        return d, Recepcion.objects.get(pk=cuerpo["id"])

    def ids(self, consulta, u=None):
        r = self.como(u or self.lider).get("/api/despachos/?generadas=1&" + consulta)
        self.assertEqual(r.status_code, 200, r.content)
        return {x["id"] for x in r.json()["results"]}

    def test_un_filtro_que_no_vale_responde_400_con_el_campo(self):
        # Antes: un estado que no existe daba una lista vacía sin decir nada
        casos = {
            "estado=RECIBIDA,INVENTADO": "estado",
            "receptor=abc": "receptor",
            "cliente=0": "cliente",
            "recibida_desde=ayer": "recibida_desde",
            "recibida_desde=2030-02-01&recibida_hasta=2030-01-01": "recibida_hasta",
            "desde=2030-02-01&hasta=2030-01-01": "hasta",
            "generadas=si": "generadas",
        }
        for consulta, campo in casos.items():
            with self.subTest(consulta):
                r = self.como(self.lider).get("/api/despachos/?" + consulta)
                self.assertEqual(r.status_code, 400, r.content)
                self.assertEqual(r.json()["codigo"], "validacion")
                self.assertIn(campo, r.json()["errores"])

    def test_por_cliente_por_quien_recibio_y_buscando_sus_nombres(self):
        d1, _ = self.recibida_por(self.op2)  # Ana Ruiz, en «Obra» (Cliente de prueba)
        d2, _ = self.recibida_por(self.op3, proyecto("Obra sur", cliente="Cliente Dos"))  # Bruno Mesa
        _, sin_recibir = self.despachada()
        cliente_dos = self.p.cliente_id
        self.assertEqual(self.ids(f"cliente={cliente_dos}"), {d2["id"], sin_recibir["id"]})
        self.assertEqual(self.ids(f"receptor={self.op2.pk}"), {d1["id"]})
        self.assertEqual(self.ids("q=ruiz"), {d1["id"]})
        self.assertEqual(self.ids("q=cliente dos"), {d2["id"], sin_recibir["id"]})
        self.assertEqual(self.ids("estado=despachada"), {sin_recibir["id"]})  # en minúsculas también vale

    def test_fecha_de_recepcion_la_de_la_firma_en_el_celular_en_dias_de_colombia(self):
        d1, r1 = self.recibida_por(self.op2)
        d2, r2 = self.recibida_por(self.op3)
        # Firmada sin señal a las 11:30 p. m. del 6 de enero (Colombia) y subida dos días después: cuenta el 6
        Recepcion.objects.filter(pk=r1.pk).update(
            firmada_en_dispositivo=datetime(2030, 1, 7, 4, 30, tzinfo=UTC),
            recibida_en=datetime(2030, 1, 9, 15, tzinfo=UTC),
        )
        # Sin hora del celular cuenta la llegada: 9 ene 04:00 UTC es todavía el 8 en Colombia
        Recepcion.objects.filter(pk=r2.pk).update(
            firmada_en_dispositivo=None, recibida_en=datetime(2030, 1, 9, 4, tzinfo=UTC)
        )
        self.assertEqual(self.ids("recibida_desde=2030-01-06&recibida_hasta=2030-01-06"), {d1["id"]})
        self.assertEqual(self.ids("recibida_desde=2030-01-07"), {d2["id"]})
        self.assertEqual(self.ids("recibida_hasta=2030-01-08"), {d1["id"], d2["id"]})
        self.assertEqual(self.ids("recibida_desde=2030-01-09"), set())

    def test_la_lista_dice_quien_recibio_y_cuando(self):
        d, rec = self.recibida_por(self.op2)
        _, sin_recibir = self.despachada()
        filas = {x["id"]: x for x in self.como(self.alm).get("/api/despachos/?generadas=1").json()["results"]}
        self.assertEqual(filas[d["id"]]["recibida_por_nombre"], "Ana Ruiz")
        self.assertEqual(filas[d["id"]]["recibida_el"][:10], "2030-01-06")  # la firma del celular
        self.assertEqual(filas[sin_recibir["id"]]["recibida_por_nombre"], "")
        self.assertIsNone(filas[sin_recibir["id"]]["recibida_el"])

    def test_el_historial_no_consulta_mas_con_mas_remisiones(self):
        # AUD-72: cada fila leía otra vez la configuración de la empresa, con su logo, para escribir el número
        self.recibida_por(self.op2)
        c = self.como(self.alm)
        with CaptureQueriesContext(connection) as una:
            c.get("/api/despachos/?generadas=1")
        for _ in range(3):
            self.recibida_por(self.op3)
        Empresa.objects.filter(pk=1).update(digitos_remision=6)
        with CaptureQueriesContext(connection) as cuatro:
            filas = c.get("/api/despachos/?generadas=1").json()["results"]
        self.assertEqual(len(cuatro), len(una))
        self.assertEqual({len(x["numero_texto"]) for x in filas}, {6})  # el formato sigue saliendo de la configuración

    def test_lo_que_espera_por_almacen_sube_al_generar_y_baja_al_despachar_o_anular(self):
        # AUD-134: la Bandeja cuenta con `count` y abre el Historial con el mismo filtro
        c = self.como(self.alm)

        def espera(estado):
            r = c.get(f"/api/despachos/?generadas=1&estado={estado}").json()
            self.assertEqual(r["count"], len(r["results"]))
            return r["count"]

        def accion(d, cual, **datos):
            r = c.post(f"/api/despachos/{d['id']}/{cual}/", {"version": d["version"], **datos}, format="json")
            self.assertEqual(r.status_code, 200, r.content)
            return r.json()

        self.assertEqual(espera("GENERADA"), 0)
        lleva = [{"material": self.cable.id, "cantidad": "1"}]
        una, otra = (self.remision(self.autorizada(), lleva, es_ultima=True) for _ in range(2))
        self.assertEqual(espera("GENERADA"), 2)
        una = accion(una, "despachar", conductor="Luis")
        self.assertEqual(espera("GENERADA"), 1)
        accion(otra, "anular", motivo="Se repitió")
        self.assertEqual(espera("GENERADA"), 0)
        una = accion(una, "no-entregada", motivo="La obra estaba cerrada")
        self.assertEqual(espera("PENDIENTE_ENTREGA"), 1)
        accion(una, "despachar", conductor="Luis")
        self.assertEqual(espera("PENDIENTE_ENTREGA"), 0)

    def test_el_permiso_y_lo_que_ya_se_pedia_no_cambian(self):
        s, d = self.despachada()
        propias = self.como(self.op).get("/api/despachos/?generadas=1").json()["results"]
        self.assertEqual([x["id"] for x in propias], [d["id"]])  # las de sus solicitudes (AUD-106)
        r = self.como(self.alm).get(f"/api/despachos/?solicitud={s['id']}")  # el detalle de la solicitud
        self.assertEqual([x["id"] for x in r.json()["results"]], [d["id"]])
        self.assertEqual(self.como(self.alm).get(f"/api/despachos/{d['id']}/?estado=X").status_code, 200)
