"""Preparar el despacho (#40, §7.2, D5): copia de trabajo, solicitud intacta, permisos, bitácora y concurrencia."""

import uuid
from unittest import mock

from django.test import TransactionTestCase
from rest_framework.test import APIClient, APITestCase

from auditoria.models import Registro
from catalogo.models import Grupo, Material
from cuentas.permisos import ADMIN, ALMACEN, DIRECTOR, LIDER, OPERATIVO
from cuentas.pruebas import usuario
from proyectos.pruebas import proyecto
from proyectos.tests_concurrencia import en_hilos
from remisiones.tests import png_b64
from solicitudes.models import Solicitud

from .models import ElementoRemision, Remision

E = Solicitud.Estado


class Base:
    def preparar_datos(self):
        self.op = usuario("op", OPERATIVO)
        self.lider = usuario("lider", LIDER)
        self.alm = usuario("alm", ALMACEN, first_name="Andrés")
        self.alm2 = usuario("alm2", ALMACEN)
        self.dir = usuario("dir", DIRECTOR)
        self.admin = usuario("adm", ADMIN)
        g = Grupo.objects.create(nombre="G")
        self.cable = Material.objects.create(codigo="100", nombre="Cable", grupo=g, unidad="MT")
        self.tubo = Material.objects.create(codigo="200", nombre="Tubo", grupo=g, unidad="UND")
        self.extra = Material.objects.create(codigo="300", nombre="Cinta", grupo=g, unidad="UND")
        self.viejo = Material.objects.create(codigo="900", nombre="Viejo", grupo=g, unidad="UND", activo=False)
        self.p = proyecto("Obra")

    def como(self, u):
        c = APIClient()
        c.force_authenticate(u)
        return c

    def autorizada(self):
        c = self.como(self.op)
        sid = str(uuid.uuid4())
        cr = c.post(
            "/api/solicitudes/",
            {
                "id": sid,
                "proyecto": self.p.id,
                "fecha_requerida": "2030-01-10",
                "elementos": [
                    {"material": self.cable.id, "cantidad": "12.5"},
                    {"material": self.tubo.id, "cantidad": "4"},
                ],
            },
            format="json",
        )
        assert cr.status_code == 201, cr.content
        s = c.post(f"/api/solicitudes/{sid}/enviar/", {"version": 1}, format="json").json()
        assert "version" in s, s
        return (
            self.como(self.lider)
            .post(
                f"/api/solicitudes/{sid}/aprobar-revision/",
                {"version": s["version"], "firma": png_b64()},
                format="json",
            )
            .json()
        )


class PrepararTests(Base, APITestCase):
    def setUp(self):
        self.preparar_datos()

    def preparar(self, s, u=None):
        return self.como(u or self.alm).post("/api/despachos/", {"solicitud": s["id"]}, format="json")

    def test_preparar_copia_lo_pedido_y_pasa_la_solicitud_a_despacho(self):
        s = self.autorizada()
        r = self.preparar(s)
        self.assertEqual(r.status_code, 201, r.content)
        d = r.json()
        self.assertEqual(d["estado"], "EN_PREPARACION")
        self.assertIsNone(d["numero"])  # el número llega al generar (#41)
        self.assertEqual([(e["codigo"], e["cantidad"]) for e in d["elementos"]], [("100", "12.50"), ("200", "4.00")])
        self.assertEqual(
            [(p["codigo"], p["pedido"], p["pendiente"]) for p in d["pedido"]][0], ("100", "12.50", "12.50")
        )
        self.assertEqual(d["acciones"], ["editar", "descartar"])
        self.assertEqual(Solicitud.objects.get(pk=s["id"]).estado, E.EN_PROCESO_DESPACHO)
        self.assertTrue(Registro.objects.filter(modelo="remisiones.Remision", accion="CREAR").exists())

    def test_una_sola_preparacion_abierta_por_solicitud(self):
        s = self.autorizada()
        a = self.preparar(s).json()
        r = self.preparar(s, self.alm2)
        self.assertEqual(r.status_code, 200)  # sigue en la que ya estaba
        self.assertEqual(r.json()["id"], a["id"])
        self.assertEqual(Remision.objects.count(), 1)

    def test_editar_cambia_la_copia_y_la_solicitud_queda_intacta(self):
        s = self.autorizada()
        d = self.preparar(s).json()
        r = self.como(self.alm).patch(
            f"/api/despachos/{d['id']}/",
            {
                "version": d["version"],
                "elementos": [
                    {"material": self.cable.id, "cantidad": "10"},
                    {"material": self.extra.id, "cantidad": "3", "observacion": "Agregado en bodega"},
                ],
            },
            format="json",
        )
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(
            [(e["codigo"], e["cantidad"], e["observacion"]) for e in r.json()["elementos"]],
            [("100", "10.00", ""), ("300", "3.00", "Agregado en bodega")],
        )
        self.assertEqual(r.json()["version"], d["version"] + 1)
        sol = self.como(self.lider).get(f"/api/solicitudes/{s['id']}/").json()
        self.assertEqual([(e["codigo"], e["cantidad"]) for e in sol["elementos"]], [("100", "12.50"), ("200", "4.00")])
        reg = Registro.objects.filter(modelo="remisiones.Remision", accion="MODIFICAR").get()
        self.assertEqual(
            reg.cambios["elementos"], [["100 × 12.5", "200 × 4"], ["100 × 10", "300 × 3 (Agregado en bodega)"]]
        )

    def test_validaciones_de_la_copia(self):
        d = self.preparar(self.autorizada()).json()
        c = self.como(self.alm)
        casos = [
            [{"material": self.tubo.id, "cantidad": "1.5"}],  # unidad sin decimales
            [{"material": self.viejo.id, "cantidad": "1"}],  # archivado y no estaba
            [{"material": self.cable.id, "cantidad": "1"}, {"material": self.cable.id, "cantidad": "2"}],  # repetido
            [{"material": self.cable.id, "cantidad": "0"}],
        ]
        for elementos in casos:
            r = c.patch(f"/api/despachos/{d['id']}/", {"version": d["version"], "elementos": elementos}, format="json")
            self.assertEqual(r.status_code, 400, elementos)
        # Versión vieja
        r = c.patch(f"/api/despachos/{d['id']}/", {"version": 99, "elementos": []}, format="json")
        self.assertEqual((r.status_code, r.json()["codigo"]), (409, "version"))

    def test_descartar_la_unica_preparacion_devuelve_la_solicitud_a_autorizada(self):
        s = self.autorizada()
        d = self.preparar(s).json()
        r = self.como(self.alm).post(f"/api/despachos/{d['id']}/descartar/", {"version": d["version"]}, format="json")
        self.assertEqual(r.json()["solicitud_estado"], E.AUTORIZADA)
        self.assertFalse(Remision.objects.exists())
        self.assertFalse(ElementoRemision.objects.exists())
        self.assertTrue(Registro.objects.filter(modelo="remisiones.Remision", accion="ELIMINAR").exists())
        # Se puede volver a preparar
        self.assertEqual(self.preparar(s).status_code, 201)

    def test_permisos(self):
        s = self.autorizada()
        for u in (self.lider, self.dir, self.admin):
            self.assertEqual(self.preparar(s, u).status_code, 403, u.username)
        self.assertEqual(self.preparar(s, self.op).status_code, 403)  # ve su solicitud, pero no prepara
        d = self.preparar(s).json()
        # Ver sí pueden la líder, el director y el administrador (sin botones)
        for u in (self.lider, self.dir, self.admin):
            r = self.como(u).get(f"/api/despachos/{d['id']}/")
            self.assertEqual((r.status_code, r.json()["acciones"]), (200, []), u.username)
            r = self.como(u).patch(f"/api/despachos/{d['id']}/", {"version": 1, "elementos": []}, format="json")
            self.assertEqual(r.status_code, 403)
        self.assertEqual(self.como(self.op).get(f"/api/despachos/{d['id']}/").status_code, 403)

    def test_solo_desde_autorizada_o_en_despacho(self):
        c = self.como(self.op)
        sid = str(uuid.uuid4())
        c.post(
            "/api/solicitudes/",
            {
                "id": sid,
                "proyecto": self.p.id,
                "fecha_requerida": "2030-01-10",
                "elementos": [{"material": self.cable.id, "cantidad": "1"}],
            },
            format="json",
        )
        c.post(f"/api/solicitudes/{sid}/enviar/", {"version": 1}, format="json")
        # En revisión: almacén ni siquiera la ve
        self.assertEqual(self.preparar({"id": sid}).status_code, 404)

    def test_una_preparacion_bloquea_cancelar_hasta_descartarla(self):
        s = self.autorizada()
        d = self.preparar(s).json()
        v = self.como(self.lider).get(f"/api/solicitudes/{s['id']}/").json()["version"]
        r = self.como(self.lider).post(
            f"/api/solicitudes/{s['id']}/cancelar/", {"motivo": "x", "version": v}, format="json"
        )
        self.assertEqual(r.status_code, 409)
        self.como(self.alm).post(f"/api/despachos/{d['id']}/descartar/", {"version": d["version"]}, format="json")
        v = self.como(self.lider).get(f"/api/solicitudes/{s['id']}/").json()["version"]
        r = self.como(self.lider).post(
            f"/api/solicitudes/{s['id']}/cancelar/", {"motivo": "x", "version": v}, format="json"
        )
        self.assertEqual(r.json()["estado"], E.CANCELADA)

    def test_avisos_y_bandeja(self):
        s = self.autorizada()
        with mock.patch("remisiones.despacho.publicar") as pub, mock.patch("solicitudes.servicios.publicar") as spub:
            d = self.preparar(s).json()
        self.assertEqual(pub.call_args.args[0], "remision.cambio")
        self.assertIn("solicitud.en_despacho", [c.args[0] for c in spub.call_args_list])
        fila = self.como(self.alm).get("/api/solicitudes/?estado=AUTORIZADA,EN_PROCESO_DESPACHO").json()["results"][0]
        self.assertEqual(fila["preparacion"]["id"], d["id"])
        self.assertEqual(fila["preparacion"]["por"], "Andrés")
        lista = self.como(self.alm).get(f"/api/despachos/?solicitud={s['id']}").json()["results"]
        self.assertEqual([(x["id"], x["total_elementos"]) for x in lista], [(d["id"], 2)])

    def test_el_prototipo_sigue_funcionando(self):
        from remisiones.models import RemisionPrototipo

        self.assertEqual(RemisionPrototipo._meta.db_table, "remisiones_remisionprototipo")
        self.assertEqual(self.como(self.alm).get("/api/remisiones/").status_code, 200)


class PrepararALaVezTests(Base, TransactionTestCase):
    def setUp(self):
        # TransactionTestCase vacía la base entre pruebas, incluidas las unidades de las migraciones de datos
        from configuracion.models import Unidad

        # save() limpia la memoria de unidades
        Unidad.objects.get_or_create(codigo="MT", defaults={"nombre": "Metro", "admite_decimales": True})
        Unidad.objects.get_or_create(codigo="UND", defaults={"nombre": "Unidad"})

    def test_dos_personas_preparan_la_misma_solicitud_a_la_vez(self):
        self.preparar_datos()
        s = self.autorizada()

        def preparar(u):
            return lambda: self.como(u).post("/api/despachos/", {"solicitud": s["id"]}, format="json").status_code

        codigos = en_hilos(preparar(self.alm), preparar(self.alm2))
        self.assertEqual(sorted(codigos), [200, 201])
        self.assertEqual(Remision.objects.count(), 1)

    def test_preparar_y_cancelar_a_la_vez(self):
        self.preparar_datos()
        s = self.autorizada()
        v = s["version"]

        def preparar():
            return self.como(self.alm).post("/api/despachos/", {"solicitud": s["id"]}, format="json").status_code

        def cancelar():
            return (
                self.como(self.lider)
                .post(f"/api/solicitudes/{s['id']}/cancelar/", {"motivo": "x", "version": v}, format="json")
                .status_code
            )

        r = en_hilos(preparar, cancelar)
        estado = Solicitud.objects.get(pk=s["id"]).estado
        if estado == E.CANCELADA:
            self.assertEqual(r, [409, 200])
            self.assertFalse(Remision.objects.exists())
        else:
            self.assertEqual((estado, r[0]), (E.EN_PROCESO_DESPACHO, 201))
            self.assertEqual(r[1], 409)
