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
        self.assertEqual(d["acciones"], ["editar", "descartar", "generar"])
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


class GenerarTests(Base, APITestCase):
    """#41: número de la serie, herencia de la solicitud, columna P, última remisión y remisión manual (D14)."""

    def setUp(self):
        self.preparar_datos()

    def preparada(self, s=None, elementos=None):
        s = s or self.autorizada()
        d = self.como(self.alm).post("/api/despachos/", {"solicitud": s["id"]}, format="json").json()
        if elementos is not None:
            d = (
                self.como(self.alm)
                .patch(f"/api/despachos/{d['id']}/", {"version": d["version"], "elementos": elementos}, format="json")
                .json()
            )
        return s, d

    def generar(self, d, es_ultima=False, u=None):
        return self.como(u or self.alm).post(
            f"/api/despachos/{d['id']}/generar/", {"version": d["version"], "es_ultima": es_ultima}, format="json"
        )

    def test_genera_con_el_siguiente_numero_y_hereda_de_la_solicitud(self):
        from configuracion.consecutivos import estado

        esperado = estado()["remision"]["siguiente"]
        s, d = self.preparada()
        r = self.generar(d)
        self.assertEqual(r.status_code, 200, r.content)
        g = r.json()
        self.assertEqual((g["estado"], g["numero"]), ("GENERADA", esperado))
        self.assertEqual(len(g["numero_texto"]), 4)  # D9: cuatro dígitos por defecto
        self.assertEqual(g["acciones"], ["despachar", "modificar", "anular"])  # #43 y #44
        self.assertIsNotNone(g["generada_en"])
        rem = Remision.objects.get(pk=d["id"])
        sol = Solicitud.objects.get(pk=s["id"])
        self.assertEqual(
            (rem.proyecto_id, rem.cliente_id, rem.generada_por), (sol.proyecto_id, sol.cliente_id, self.alm)
        )
        self.assertEqual(sol.estado, E.EN_PROCESO_DESPACHO)  # no era la última
        self.assertTrue(Registro.objects.filter(modelo="remisiones.Remision", accion="GENERAR").exists())

    def test_parcial_columna_p_y_segunda_remision_otro_dia(self):
        # Primera: 10 de 12,5 m de cable y nada de tubo
        s, d = self.preparada(elementos=[{"material": self.cable.id, "cantidad": "10"}])
        g = self.generar(d).json()
        self.assertEqual([(e["codigo"], e["pendiente"]) for e in g["elementos"]], [("100", "2.50")])
        # Segunda (remisión manual, D14): ya trae solo lo que falta
        _, d2 = self.preparada(s)
        self.assertEqual([(e["codigo"], e["cantidad"]) for e in d2["elementos"]], [("100", "2.50"), ("200", "4.00")])
        g2 = self.generar(d2, es_ultima=True).json()
        self.assertEqual(g2["numero"], g["numero"] + 1)
        self.assertEqual([e["pendiente"] for e in g2["elementos"]], ["0.00", "0.00"])
        self.assertEqual(Solicitud.objects.get(pk=s["id"]).estado, E.REMISIONADA)
        # Remisionada: ya no se prepara otra
        r = self.como(self.alm).post("/api/despachos/", {"solicitud": s["id"]}, format="json")
        self.assertEqual(r.status_code, 409)

    def test_sin_remision_manual_en_la_configuracion_no_hay_segunda(self):
        from configuracion.models import Empresa

        e = Empresa.actual()
        e.remision_manual = False
        e.save()
        s, d = self.preparada(elementos=[{"material": self.cable.id, "cantidad": "1"}])
        self.generar(d)
        r = self.como(self.alm).post("/api/despachos/", {"solicitud": s["id"]}, format="json")
        self.assertEqual((r.status_code, r.json()["codigo"]), (409, "remision_manual"))

    def test_sin_elementos_version_vieja_permisos_y_repetir(self):
        _, d = self.preparada(elementos=[])
        self.assertEqual(self.generar(d).status_code, 400)
        _, d = self.preparada()
        self.assertEqual(self.generar({**d, "version": 99}).status_code, 409)
        for u in (self.lider, self.admin):
            self.assertEqual(self.generar(d, u=u).status_code, 403)
        self.assertEqual(self.generar(d).status_code, 200)
        self.assertEqual(self.generar({**d, "version": d["version"] + 1}).json()["codigo"], "estado")  # ya generada
        # Generada: ya no se edita ni se descarta
        r = self.como(self.alm).patch(
            f"/api/despachos/{d['id']}/", {"version": d["version"] + 1, "elementos": []}, format="json"
        )
        self.assertEqual(r.status_code, 409)

    def test_aviso_al_solicitante_en_su_campana(self):
        s, d = self.preparada()
        with self.captureOnCommitCallbacks(execute=True):
            self.generar(d)
        n = self.como(self.op).get("/api/notificaciones/").json()
        n = n.get("results", n)
        fila = next(x for x in n if x["tipo"] == "remision.generada")
        self.assertEqual((fila["objeto_id"], fila["numero"]), (s["id"], s["numero"]))
        self.assertEqual(fila["texto"], "Almacén generó una remisión de tu solicitud")


class GenerarALaVezTests(Base, TransactionTestCase):
    def setUp(self):
        from configuracion.models import Unidad

        Unidad.objects.get_or_create(codigo="MT", defaults={"nombre": "Metro", "admite_decimales": True})
        Unidad.objects.get_or_create(codigo="UND", defaults={"nombre": "Unidad"})

    def test_dos_remisiones_de_solicitudes_distintas_a_la_vez_no_repiten_numero(self):
        self.preparar_datos()
        ds = []
        for _ in range(2):
            s = self.autorizada()
            ds.append(self.como(self.alm).post("/api/despachos/", {"solicitud": s["id"]}, format="json").json())

        def generar(d, u):
            return lambda: (
                self.como(u)
                .post(f"/api/despachos/{d['id']}/generar/", {"version": d["version"]}, format="json")
                .json()["numero"]
            )

        numeros = en_hilos(generar(ds[0], self.alm), generar(ds[1], self.alm2))
        self.assertEqual(len(set(numeros)), 2)
        self.assertEqual(abs(numeros[0] - numeros[1]), 1)


class EntregasParcialesTests(Base, APITestCase):
    """#42: saldo de la solicitud entre todas sus remisiones y cierre del despacho sin otra remisión."""

    def setUp(self):
        self.preparar_datos()

    def remision(self, s, elementos, es_ultima=False):
        c = self.como(self.alm)
        d = c.post("/api/despachos/", {"solicitud": s["id"]}, format="json").json()
        d = c.patch(
            f"/api/despachos/{d['id']}/", {"version": d["version"], "elementos": elementos}, format="json"
        ).json()
        return c.post(
            f"/api/despachos/{d['id']}/generar/", {"version": d["version"], "es_ultima": es_ultima}, format="json"
        ).json()

    def saldo(self, s, u=None):
        return self.como(u or self.alm).get(f"/api/despachos/saldo/?solicitud={s['id']}").json()

    def cerrar(self, s, motivo="", u=None, version=None):
        v = version or self.como(self.lider).get(f"/api/solicitudes/{s['id']}/").json()["version"]
        return self.como(u or self.alm).post(
            "/api/despachos/cerrar/", {"solicitud": s["id"], "version": v, "motivo": motivo}, format="json"
        )

    def test_saldo_entre_varias_remisiones_con_lo_agregado(self):
        s = self.autorizada()
        self.remision(s, [{"material": self.cable.id, "cantidad": "5"}])
        self.remision(s, [{"material": self.cable.id, "cantidad": "2.5"}, {"material": self.extra.id, "cantidad": "1"}])
        r = self.saldo(s)
        self.assertEqual(r["remisiones"], 2)
        self.assertEqual(
            [(f["codigo"], f["pedido"], f["enviado"], f["pendiente"]) for f in r["elementos"]],
            [("100", "12.50", "7.50", "5.00"), ("200", "4.00", "0.00", "4.00"), ("300", "0.00", "1.00", "0.00")],
        )
        self.assertTrue(r["puede_cerrar"])
        # El operativo ve el saldo de su solicitud, sin el botón de cerrar
        r = self.saldo(s, self.op)
        self.assertEqual((len(r["elementos"]), r["puede_cerrar"]), (3, False))
        # Una preparación abierta no cuenta en el saldo y no deja cerrar
        self.como(self.alm).post("/api/despachos/", {"solicitud": s["id"]}, format="json")
        r = self.saldo(s)
        self.assertEqual((r["elementos"][0]["enviado"], r["puede_cerrar"]), ("7.50", False))
        self.assertEqual(self.cerrar(s, "x").status_code, 400)

    def test_cerrar_con_saldo_pide_motivo_y_lo_deja_en_la_bitacora(self):
        s = self.autorizada()
        self.remision(s, [{"material": self.cable.id, "cantidad": "5"}])
        self.assertEqual(self.cerrar(s).status_code, 400)
        r = self.cerrar(s, "El cliente ya no necesita el tubo")
        self.assertEqual(r.json()["estado"], E.REMISIONADA)
        reg = Registro.objects.filter(objeto_id=s["id"], accion="MODIFICAR", detalle__startswith="Cerró").get()
        self.assertEqual(reg.detalle, "Cerró el despacho: El cliente ya no necesita el tubo")
        self.assertEqual(reg.cambios["quedo_pendiente"], ["100 × 7.5", "200 × 4"])
        # Ya no se prepara otra
        self.assertEqual(
            self.como(self.alm).post("/api/despachos/", {"solicitud": s["id"]}, format="json").status_code, 409
        )

    def test_cerrar_sin_saldo_no_pide_motivo(self):
        s = self.autorizada()
        self.remision(s, [{"material": self.cable.id, "cantidad": "12.5"}, {"material": self.tubo.id, "cantidad": "4"}])
        self.assertEqual(self.cerrar(s).json()["estado"], E.REMISIONADA)

    def test_cerrar_reglas(self):
        s = self.autorizada()
        # Sin ninguna remisión generada no se cierra (para eso se cancela la solicitud)
        self.como(self.alm).post("/api/despachos/", {"solicitud": s["id"]}, format="json")
        self.assertEqual(self.cerrar(s, "x").status_code, 400)
        s2 = self.autorizada()
        self.remision(s2, [{"material": self.cable.id, "cantidad": "1"}])
        self.assertEqual(self.cerrar(s2, "x", u=self.lider).status_code, 403)
        self.assertEqual(self.cerrar(s2, "x", version=1).status_code, 409)  # versión vieja
        self.assertEqual(self.cerrar(s2, "x").status_code, 200)
        self.assertEqual(self.cerrar(s2, "x").json()["codigo"], "estado")  # ya cerrada
        # Quien no ve la solicitud no ve su saldo
        otro = usuario("op2", OPERATIVO)
        self.assertEqual(self.como(otro).get(f"/api/despachos/saldo/?solicitud={s2['id']}").status_code, 404)

    def test_la_ultima_remision_cierra_y_avisa(self):
        s = self.autorizada()
        with mock.patch("solicitudes.servicios.publicar") as pub:
            self.remision(s, [{"material": self.cable.id, "cantidad": "1"}], es_ultima=True)
        self.assertIn("solicitud.remisionada", [c.args[0] for c in pub.call_args_list])
        self.assertEqual(Solicitud.objects.get(pk=s["id"]).estado, E.REMISIONADA)
        # La solicitud original sigue completa para consulta
        sol = self.como(self.lider).get(f"/api/solicitudes/{s['id']}/").json()
        self.assertEqual([(e["codigo"], e["cantidad"]) for e in sol["elementos"]], [("100", "12.50"), ("200", "4.00")])


class DespacharTests(Base, APITestCase):
    """#43: conductor en texto libre (D15, P5: solo el nombre), sin asignación (D16)."""

    def setUp(self):
        self.preparar_datos()

    def generada(self):
        s = self.autorizada()
        c = self.como(self.alm)
        d = c.post("/api/despachos/", {"solicitud": s["id"]}, format="json").json()
        return s, c.post(f"/api/despachos/{d['id']}/generar/", {"version": d["version"]}, format="json").json()

    def despachar(self, d, conductor, u=None, version=None):
        return self.como(u or self.alm).post(
            f"/api/despachos/{d['id']}/despachar/",
            {"version": version or d["version"], "conductor": conductor},
            format="json",
        )

    def test_despachar_con_el_nombre_limpio_y_queda_en_la_bitacora(self):
        s, d = self.generada()
        self.assertEqual(d["acciones"], ["despachar", "modificar", "anular"])  # #44
        r = self.despachar(d, "  Juan   Pérez  ")
        self.assertEqual(r.status_code, 200, r.content)
        g = r.json()
        self.assertEqual(
            (g["estado"], g["conductor"], g["despachada_por_nombre"]), ("DESPACHADA", "Juan Pérez", "Andrés")
        )
        self.assertEqual(g["acciones"], ["modificar", "no_entregada", "anular"])  # #44
        reg = Registro.objects.get(modelo="remisiones.Remision", accion="DESPACHAR")
        self.assertEqual(reg.cambios["conductor"], [None, "Juan Pérez"])
        self.assertEqual(Solicitud.objects.get(pk=s["id"]).estado, E.EN_PROCESO_DESPACHO)  # la solicitud no cambia

    def test_reglas(self):
        _, d = self.generada()
        self.assertEqual(self.despachar(d, "   ").status_code, 400)  # obligatorio
        self.assertEqual(self.despachar(d, "x", u=self.lider).status_code, 403)
        self.assertEqual(self.despachar(d, "x", version=99).status_code, 409)
        self.assertEqual(self.despachar(d, "Ana").status_code, 200)
        r = self.despachar(d, "Otra", version=d["version"] + 1)
        self.assertEqual(r.json()["codigo"], "estado")  # ya despachada
        # Una en preparación no se despacha
        s = self.autorizada()
        p = self.como(self.alm).post("/api/despachos/", {"solicitud": s["id"]}, format="json").json()
        self.assertEqual(self.despachar(p, "Ana").json()["codigo"], "estado")

    def test_sugiere_conductores_ya_usados_sin_repetir(self):
        for nombre in ("Juan Pérez", "juan pérez", "Ana Ruiz"):
            _, d = self.generada()
            self.despachar(d, nombre)
        c = self.como(self.alm)
        self.assertEqual(sorted(c.get("/api/despachos/conductores/").json()), ["Ana Ruiz", "juan pérez"])
        self.assertEqual(c.get("/api/despachos/conductores/?q=ana").json(), ["Ana Ruiz"])
        self.assertEqual(self.como(self.op).get("/api/despachos/conductores/").status_code, 403)

    def test_aviso_al_solicitante(self):
        s, d = self.generada()
        with self.captureOnCommitCallbacks(execute=True):
            self.despachar(d, "Ana")
        n = self.como(self.op).get("/api/notificaciones/").json()
        n = n.get("results", n)
        fila = next(x for x in n if x["tipo"] == "remision.despachada")
        self.assertEqual((fila["objeto_id"], fila["numero"]), (s["id"], s["numero"]))
