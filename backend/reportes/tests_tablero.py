"""Tablero de la directora (D32): cada cifra con datos conocidos, contra la lista que abre, por perfil, con filtros, al
cambiar de día en Colombia y sin datos. Datos sintéticos; las fechas se fijan moviendo el reloj."""

import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta
from unittest import mock
from zoneinfo import ZoneInfo

from django.core.exceptions import PermissionDenied
from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APITestCase

from cuentas.permisos import DIRECTOR, PERFILES
from cuentas.pruebas import usuario
from proyectos.models import Cliente
from proyectos.pruebas import proyecto
from recepcion.tests import FIRMA
from recepcion.tests import Base as BaseRecepcion
from remisiones.models import Remision
from solicitudes.models import Solicitud

from .tablero import tablero

BOGOTA = ZoneInfo("America/Bogota")


def dia(mes, d, hora=10, minuto=0):
    return datetime(2030, mes, d, hora, minuto, tzinfo=BOGOTA)


@contextmanager
def reloj(cuando):
    with mock.patch("django.utils.timezone.now", return_value=cuando):
        yield


class Base(BaseRecepcion):
    HOY = dia(1, 31)  # jueves

    def setUp(self):
        super().setUp()
        self.p.cliente = Cliente.objects.create(nombre="Cliente Uno")
        self.p.save()

    def ver(self, consulta="", u=None, cuando=None):
        with reloj(cuando or self.HOY):
            r = self.como(u or self.dir).get(f"/api/tablero/{consulta}")
        self.assertEqual(r.status_code, 200, r.content)
        return r.json()

    def enviada(self, cuando, requerida="2030-06-01", p=None):
        c, sid = self.como(self.op), str(uuid.uuid4())
        with reloj(cuando):
            c.post(
                "/api/solicitudes/",
                {
                    "id": sid,
                    "proyecto": (p or self.p).id,
                    "fecha_requerida": requerida,
                    "elementos": [{"material": self.cable.id, "cantidad": "2"}],
                },
                format="json",
            )
            r = c.post(f"/api/solicitudes/{sid}/enviar/", {"version": 1}, format="json")
        assert r.status_code == 200, r.content
        return sid

    def mover(self, sid, accion, cuando, u=None, **cuerpo):
        with reloj(cuando):
            v = Solicitud.objects.get(pk=sid).version
            r = self.como(u or self.lider).post(
                f"/api/solicitudes/{sid}/{accion}/", {"version": v, **cuerpo}, format="json"
            )
        assert r.status_code == 200, r.content

    def autorizar(self, sid, cuando):
        self.mover(sid, "aprobar-revision", cuando, firma=FIRMA)

    def generada(self, sid, cuando, es_ultima=True):
        with reloj(cuando):
            return self.remision({"id": sid}, [{"material": self.cable.id, "cantidad": "2"}], es_ultima)

    def accion(self, g, accion, cuando, **cuerpo):
        with reloj(cuando):
            v = Remision.objects.get(pk=g["id"]).version
            r = self.como(self.alm).post(f"/api/despachos/{g['id']}/{accion}/", {"version": v, **cuerpo}, format="json")
        assert r.status_code == 200, r.content

    def llega(self, g, cuando, novedad=""):
        with reloj(cuando):
            q = self.escanear(g).json()
            e = q["elementos"][0]["id"]
            fila = {"elemento": e, "resultado": "RECIBIDO"}
            if novedad:
                fila = {"elemento": e, "resultado": "NOVEDAD", "recibido": "1", "novedad": novedad}
            cuerpo = {
                "id": str(uuid.uuid4()),
                "remision": g["id"],
                "version": q["version"],
                "firmada_en": cuando.isoformat(),
                "elementos": [fila],
                "firma": FIRMA,
            }
            r = self.como(self.op2).post("/api/recepciones/", cuerpo, format="json")
        assert r.status_code == 201, r.content


class CifrasTests(Base, APITestCase):
    """Un mes con de todo. Hoy es 31 de enero de 2030."""

    def setUp(self):
        super().setUp()
        with reloj(dia(1, 30)):  # un borrador: no se cuenta en ninguna parte
            self.como(self.op).post(
                "/api/solicitudes/", {"id": str(uuid.uuid4()), "proyecto": self.p.id}, format="json"
            )
        self.revision = self.enviada(dia(1, 30), requerida="2030-02-02")  # vence en 2 días
        self.devuelta = self.enviada(dia(1, 10), requerida="2030-01-05")  # ya se pasó la fecha
        self.mover(self.devuelta, "devolver", dia(1, 11), comentario="Falta la cantidad")
        self.firma = self.enviada(dia(1, 20), requerida="2030-02-03")  # a 3 días: todavía no vence
        self.mover(self.firma, "aprobar-revision", dia(1, 28))
        self.cancelada = self.enviada(dia(1, 3), requerida="2030-01-04")
        self.mover(self.cancelada, "cancelar", dia(1, 9), motivo="Se aplazó")
        # Con novedades: enviada a autorizada, 2 días; despachada a recibida, 6 horas
        a = self.enviada(dia(1, 7))
        self.autorizar(a, dia(1, 9))
        self.con_novedad = self.generada(a, dia(1, 10))
        self.accion(self.con_novedad, "despachar", dia(1, 14, 8), conductor="Luis")
        self.llega(self.con_novedad, dia(1, 14, 14), novedad="Uno llegó roto")
        # Bien, y modificada antes de salir (dos versiones, una sola remisión): 4 días y 24 horas
        b = self.enviada(dia(1, 7))
        self.autorizar(b, dia(1, 11))
        self.bien = self.generada(b, dia(1, 21))
        self.accion(
            self.bien,
            "modificar",
            dia(1, 21),
            motivo="Sale menos",
            elementos=[{"material": self.cable.id, "cantidad": "1"}],
        )
        self.accion(self.bien, "despachar", dia(1, 22), conductor="Ana")
        self.llega(self.bien, dia(1, 23))
        # Del mes pasado, en camino y no entregada; en proceso de despacho, con una anulada y otra sin despachar
        c = self.enviada(dia(1, 1) - timedelta(days=5))
        self.autorizar(c, dia(1, 1) - timedelta(days=4))
        self.vieja = self.generada(c, dia(1, 1) - timedelta(days=3))
        self.accion(self.vieja, "despachar", dia(1, 1) - timedelta(days=2), conductor="Luis")
        self.en_despacho = self.enviada(dia(1, 24))
        self.autorizar(self.en_despacho, dia(1, 24))
        anulada = self.generada(self.en_despacho, dia(1, 25), es_ultima=False)
        self.accion(anulada, "anular", dia(1, 26), motivo="Error")
        self.sin_salir = self.generada(self.en_despacho, dia(1, 30), es_ultima=False)

    def valores(self, t):
        v = {x["estado"]: x["valor"] for x in t["solicitudes"] + t["remisiones"]}
        v |= {k: t["atencion"][k]["valor"] for k in ("firma", "vence")}
        claves = ("enviadas", "remisionadas", "canceladas", "generadas", "recibidas", "con_novedades", "anuladas")
        return v | {k: t["periodo"][k]["valor"] for k in claves}

    def cifras(self, t):
        yield from t["atencion"].items()
        yield from ((x["estado"], x) for x in t["solicitudes"] + t["remisiones"])
        yield from ((k, x) for k, x in t["periodo"].items() if isinstance(x, dict) and "filtro" in x)

    def test_cada_cifra(self):
        self.assertEqual(
            self.valores(self.ver()),
            {
                "firma": 1,
                "vence": 2,
                "EN_REVISION": 1,
                "DEVUELTA": 1,
                "PENDIENTE_APROBACION_CLIENTE": 0,
                "PENDIENTE_AUTORIZACION": 1,
                "AUTORIZADA": 0,
                "EN_PROCESO_DESPACHO": 1,
                "GENERADA": 1,
                "DESPACHADA": 1,
                "PENDIENTE_ENTREGA": 0,
                "enviadas": 7,
                "remisionadas": 2,
                "canceladas": 1,
                "generadas": 4,  # la modificada tiene dos versiones y cuenta una vez; la anulada también se generó
                "recibidas": 2,
                "con_novedades": 1,
                "anuladas": 1,
            },
        )

    def test_el_numero_y_la_lista_que_abre_coinciden(self):
        rutas = {"solicitudes": "/api/solicitudes/", "remisiones": "/api/despachos/"}
        for consulta in (
            "",
            "?periodo=semana",
            f"?periodo=fechas&desde=2029-12-01&hasta=2030-01-10&proyecto={self.p.id}",
        ):
            t = self.ver(consulta)
            for clave, x in self.cifras(t):
                fijo = {"generadas": "1"} if x["lista"] == "remisiones" else {}  # lo que siempre manda el Historial
                with self.subTest(consulta=consulta, cifra=clave), reloj(self.HOY):
                    r = self.como(self.dir).get(rutas[x["lista"]], {**fijo, **x["filtro"]})
                    self.assertEqual((r.status_code, r.json()["count"]), (200, x["valor"]))

    def test_atascos_por_el_historial_de_estados_y_no_por_la_ultima_edicion(self):
        with reloj(self.HOY):  # una edición de hoy no lo desatasca
            Solicitud.objects.get(pk=self.devuelta).save()
        t = self.ver()["atascos"]
        self.assertEqual((t["dias"], t["total"]), (3, 4))
        self.assertEqual(
            [(x["tipo"], x["id"], x["estado"], x["dias"]) for x in t["filas"]],
            [
                ("remision", self.vieja["id"], "DESPACHADA", 32),
                ("solicitud", self.devuelta, "DEVUELTA", 20),
                ("solicitud", self.en_despacho, "EN_PROCESO_DESPACHO", 6),
                ("solicitud", self.firma, "PENDIENTE_AUTORIZACION", 3),  # el umbral justo cuenta
            ],
        )
        self.assertEqual((t["filas"][0]["proyecto"], t["filas"][0]["numero"]), ("Obra", self.vieja["numero_texto"]))
        with reloj(self.HOY):
            self.accion(self.vieja, "no-entregada", self.HOY, motivo="Varada")
        self.assertNotIn(self.vieja["id"], [x["id"] for x in self.ver()["atascos"]["filas"]])  # se movió hoy

    def test_tiempos_tipicos_y_con_cuantas_se_calculo(self):
        t = self.ver()["periodo"]["tiempos"]
        # Autorizadas en enero: 2 días, 4 días y el mismo día. Recibidas: 6 y 24 horas
        self.assertEqual(t["enviada_a_autorizada"], {"segundos": 2 * 86400, "calculado_con": 3})
        self.assertEqual(t["despachada_a_recibida"], {"segundos": 15 * 3600, "calculado_con": 2})

    def test_semanas_del_periodo_con_las_vacias(self):
        s = self.ver()["periodo"]["semanas"]
        self.assertEqual(
            (s[0]["desde"], s[0]["hasta"], s[-1]["desde"], s[-1]["hasta"]),
            ("2030-01-01", "2030-01-06", "2030-01-28", "2030-01-31"),
        )
        self.assertEqual([x["enviadas"] for x in s], [1, 3, 1, 1, 1])
        self.assertEqual([x["recibidas"] for x in s], [0, 0, 1, 1, 0])

    def test_novedades_dicen_que_se_reporto(self):
        n = self.ver()["novedades"]
        self.assertEqual([x["remision"] for x in n], [self.con_novedad["id"]])
        self.assertEqual(
            (n[0]["proyecto"], n[0]["recibio"], n[0]["numero"]), ("Obra", "Ana Ruiz", self.con_novedad["numero_texto"])
        )
        self.assertEqual(
            n[0]["elementos"], [{"nombre": "Cable", "enviado": "2.00", "recibido": "1.00", "novedad": "Uno llegó roto"}]
        )

    def test_proyecto_y_cliente_filtran_todo_y_el_periodo_solo_su_seccion(self):
        otro = proyecto("Otra obra")
        otro.cliente = Cliente.objects.create(nombre="Cliente Dos")
        otro.save()
        self.enviada(dia(1, 30), p=otro)
        for filtro in (f"proyecto={otro.id}", f"cliente={otro.cliente_id}"):
            t = self.ver("?" + filtro)
            con_algo = {k: n for k, n in self.valores(t).items() if n}
            self.assertEqual(con_algo, {"EN_REVISION": 1, "enviadas": 1}, filtro)
            self.assertEqual((t["atascos"]["total"], t["novedades"]), (0, []), filtro)
        mes, corto = self.ver(), self.ver("?periodo=fechas&desde=2030-01-09&hasta=2030-01-09")
        for k in ("atencion", "solicitudes", "remisiones", "atascos", "novedades"):
            self.assertEqual(mes[k], corto[k], k)
        self.assertEqual((corto["periodo"]["canceladas"]["valor"], corto["periodo"]["enviadas"]["valor"]), (1, 0))


class ReglasTests(Base, APITestCase):
    def test_solo_la_directora(self):
        for perfil in PERFILES:
            r = self.como(usuario(f"t_{perfil}", perfil)).get("/api/tablero/")
            self.assertEqual(r.status_code, 200 if perfil == DIRECTOR else 403, perfil)
        self.assertEqual(self.como(None).get("/api/tablero/").status_code, 401)
        with self.assertRaises(PermissionDenied):  # la regla de verdad está en el servicio
            tablero(self.lider, {"periodo": "mes"})

    def test_sin_datos(self):
        t = self.ver()
        self.assertEqual({x["valor"] for x in t["solicitudes"] + t["remisiones"]}, {0})
        self.assertEqual((t["atascos"]["filas"], t["novedades"]), ([], []))
        self.assertEqual(
            t["periodo"]["tiempos"],
            {k: {"segundos": None, "calculado_con": 0} for k in ("enviada_a_autorizada", "despachada_a_recibida")},
        )

    def test_los_filtros_se_validan(self):
        for malo, campo in {
            "periodo=siempre": "periodo",
            "periodo=fechas&hasta=2030-01-01": "desde",
            "periodo=fechas&desde=2030-01-02&hasta=2030-01-01": "hasta",
            "periodo=fechas&desde=2028-01-02&hasta=2030-01-01": "hasta",
            "proyecto=x": "proyecto",
        }.items():
            r = self.como(self.dir).get("/api/tablero/?" + malo)
            self.assertEqual((r.status_code, r.json()["codigo"]), (400, "validacion"), malo)
            self.assertIn(campo, r.json()["errores"], malo)
        for lista, malo in (("solicitudes", "cancelada_"), ("solicitudes", "enviada_"), ("despachos", "anulada_")):
            r = self.como(self.dir).get(f"/api/{lista}/?{malo}desde=2030-01-02&{malo}hasta=2030-01-01")
            self.assertEqual(r.status_code, 400, malo)

    def test_el_dia_cambia_a_medianoche_de_colombia(self):
        """A las 11 p. m. en Colombia ya es el día siguiente en UTC, donde guarda la base."""
        self.enviada(dia(1, 31, 23), requerida="2030-02-03")
        noche, manana = dia(1, 31, 23, 30), dia(2, 1, 0, 30)
        t = self.ver(cuando=noche)
        self.assertEqual((t["hoy"], t["periodo"]["enviadas"]["valor"]), ("2030-01-31", 1))
        self.assertEqual(t["atencion"]["vence"]["valor"], 0)  # faltan 3 días
        t = self.ver(cuando=manana)
        self.assertEqual((t["hoy"], t["periodo"]["enviadas"]["valor"]), ("2030-02-01", 0))  # fue en enero
        self.assertEqual(t["atencion"]["vence"]["valor"], 1)  # faltan 2

    def test_la_semana_empieza_el_lunes(self):
        for d, desde in ((28, "2030-01-28"), (27, "2030-01-21")):
            p = self.ver("?periodo=semana", cuando=dia(1, d))["periodo"]
            self.assertEqual((p["desde"], p["hasta"]), (desde, f"2030-01-{d}"))

    def test_las_consultas_no_crecen_con_los_datos(self):
        def crear(n, desde):
            sols = Solicitud.objects.bulk_create(
                Solicitud(
                    solicitante=self.op,
                    proyecto=self.p,
                    cliente=self.p.cliente,
                    numero=f"SOL-T-{desde + i}",
                    estado=["EN_REVISION", "PENDIENTE_AUTORIZACION", "EN_PROCESO_DESPACHO"][i % 3],
                    enviada_en=self.HOY - timedelta(days=i % 20),
                    fecha_requerida=self.HOY.date(),
                )
                for i in range(n)
            )
            Remision.objects.bulk_create(
                Remision(
                    solicitud=s,
                    proyecto=self.p,
                    creada_por=self.alm,
                    numero=desde + i + 1,
                    estado="GENERADA",
                    generada_en=self.HOY - timedelta(days=i % 20),
                )
                for i, s in enumerate(sols)
            )

        crear(10, 0)
        self.ver()  # la primera lee además el perfil de la persona
        with CaptureQueriesContext(connection) as diez:
            self.ver()
        crear(190, 10)
        with CaptureQueriesContext(connection) as doscientas:
            t = self.ver()
        self.assertEqual(sum(x["valor"] for x in t["solicitudes"]), 200)
        self.assertEqual(len(doscientas), len(diez))
        self.assertLessEqual(len(diez), 16)
        texto = " ".join(q["sql"] for q in doscientas)
        for pesado in ("pdf_oficial", "png", "imagen_firma"):
            self.assertNotIn(pesado, texto)
