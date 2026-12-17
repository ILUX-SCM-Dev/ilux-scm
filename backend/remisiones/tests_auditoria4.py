"""Auditoría 4 (almacén y remisiones, #39–#43): integridad histórica (AUD-36), cierre con saldo (AUD-37), versión de
la solicitud y avisos del despacho (AUD-38), versión vigente (AUD-41), catálogo cambiado durante la preparación
(AUD-42) y operaciones simultáneas (AUD-43 en adelante). Datos sintéticos; PostgreSQL real en las de hilos."""

from decimal import Decimal
from unittest import mock

from django.db import IntegrityError, transaction
from django.test import TransactionTestCase
from rest_framework.test import APITestCase

from auditoria.models import Registro
from configuracion.consecutivos import estado as estado_consecutivos
from configuracion.models import Empresa, Unidad
from proyectos.models import Cliente
from proyectos.tests_concurrencia import en_hilos
from solicitudes.models import Solicitud
from solicitudes.servicios import huella

from .models import ElementoRemision, Remision, VersionRemision
from .tests_despacho import Base

E = Solicitud.Estado


class Ayudas(Base):
    def setUp(self):
        Unidad.objects.get_or_create(codigo="MT", defaults={"nombre": "Metro", "admite_decimales": True})
        Unidad.objects.get_or_create(codigo="UND", defaults={"nombre": "Unidad"})
        self.preparar_datos()

    def abrir(self, s, u=None):
        return self.como(u or self.alm).post("/api/despachos/", {"solicitud": s["id"]}, format="json").json()

    def editar(self, d, elementos, u=None):
        return (
            self.como(u or self.alm)
            .patch(f"/api/despachos/{d['id']}/", {"version": d["version"], "elementos": elementos}, format="json")
            .json()
        )

    def generar(self, d, es_ultima=False, u=None, version=None):
        return self.como(u or self.alm).post(
            f"/api/despachos/{d['id']}/generar/",
            {"version": version or d["version"], "es_ultima": es_ultima},
            format="json",
        )

    def remision(self, s, elementos, es_ultima=False):
        d = self.editar(self.abrir(s), elementos)
        r = self.generar(d, es_ultima)
        assert r.status_code == 200, r.content
        return r.json()

    def version_sol(self, s):
        return Solicitud.objects.get(pk=s["id"]).version

    def cerrar(self, s, version, motivo="", u=None):
        return self.como(u or self.alm).post(
            "/api/despachos/cerrar/", {"solicitud": s["id"], "version": version, "motivo": motivo}, format="json"
        )


class IntegridadHistoricaTests(Ayudas, APITestCase):
    """AUD-36: una remisión generada muestra lo que se emitió aunque después cambien el catálogo o el proyecto."""

    def test_renombrar_material_proyecto_y_cliente_no_cambia_la_remision_generada(self):
        cli = Cliente.objects.create(nombre="Cliente Uno")
        self.p.cliente = cli
        self.p.save()
        s = self.autorizada()
        g = self.remision(s, [{"material": self.cable.id, "cantidad": "5.25"}])
        self.como(self.alm).post(
            f"/api/despachos/{g['id']}/despachar/", {"version": g["version"], "conductor": "Ana"}, format="json"
        )
        self.cable.nombre, self.cable.unidad = "Cable renombrado", "UND"
        self.cable.save()
        self.p.nombre = "Obra renombrada"
        self.p.save()
        cli.nombre = "Cliente renombrado"
        cli.save()
        d = self.como(self.alm).get(f"/api/despachos/{g['id']}/").json()
        self.assertEqual(d["origen"], "generada")
        self.assertEqual(
            [(e["codigo"], e["nombre"], e["unidad"], e["cantidad"]) for e in d["elementos"]],
            [("100", "Cable", "MT", "5.25")],
        )
        self.assertEqual(d["solicitud_datos"]["proyecto_nombre"], "Obra")
        self.assertEqual(d["solicitud_datos"]["cliente_nombre"], "Cliente Uno")
        self.assertEqual(d["conductor"], "Ana")  # el despacho es un hecho posterior, aparte de la foto
        v = VersionRemision.objects.get(remision_id=g["id"])
        self.assertEqual(v.contenido_sha256, huella(v.contenido))
        self.assertEqual(d["contenido_sha256"], v.contenido_sha256)
        self.assertEqual(v.contenido["elementos"][0]["pendiente"], "7.25")  # columna P de ese momento
        reg = Registro.objects.get(objeto_id=g["id"], accion="GENERAR")
        self.assertEqual(reg.cambios["contenido_sha256"], v.contenido_sha256)

    def test_la_preparacion_usa_el_catalogo_de_hoy(self):
        s = self.autorizada()
        d = self.abrir(s)
        self.cable.nombre = "Cable nuevo"
        self.cable.save()
        d = self.como(self.alm).get(f"/api/despachos/{d['id']}/").json()
        self.assertEqual((d["origen"], d["elementos"][0]["nombre"]), ("preparacion", "Cable nuevo"))

    def test_una_generada_antes_de_la_foto_dice_que_usa_los_datos_actuales(self):
        s = self.autorizada()
        g = self.remision(s, [{"material": self.cable.id, "cantidad": "1"}])
        VersionRemision.objects.filter(remision_id=g["id"]).update(contenido=None, contenido_sha256="")
        d = self.como(self.alm).get(f"/api/despachos/{g['id']}/").json()
        self.assertEqual(d["origen"], "actual")  # no se inventa el pasado
        self.assertIsNone(d["contenido_sha256"])
        self.assertEqual(d["elementos"][0]["nombre"], "Cable")


class CierreConSaldoTests(Ayudas, APITestCase):
    """AUD-37: marcarla «última» con saldo cierra igual que «Cerrar despacho»; lo que quedó también queda escrito."""

    def test_ultima_con_saldo_omitidos_sustituciones_y_adicionales_queda_en_la_bitacora(self):
        s = self.autorizada()
        # Se omite el tubo, se envía menos cable y se agrega cinta (sustitución o adicional, sin pedido)
        g = self.remision(
            s,
            [{"material": self.cable.id, "cantidad": "10"}, {"material": self.extra.id, "cantidad": "4"}],
            es_ultima=True,
        )
        self.assertEqual(Solicitud.objects.get(pk=s["id"]).estado, E.REMISIONADA)
        reg = Registro.objects.get(objeto_id=g["id"], accion="GENERAR")
        self.assertEqual(reg.cambios["quedo_pendiente"], ["100 × 2.5", "200 × 4"])
        self.assertTrue(reg.cambios["es_ultima"])

    def test_ultima_sin_saldo_no_deja_pendientes(self):
        s = self.autorizada()
        g = self.remision(
            s,
            [{"material": self.cable.id, "cantidad": "12.5"}, {"material": self.tubo.id, "cantidad": "5"}],
            es_ultima=True,
        )
        self.assertIsNone(Registro.objects.get(objeto_id=g["id"], accion="GENERAR").cambios["quedo_pendiente"])

    def test_no_ultima_no_escribe_pendientes(self):
        s = self.autorizada()
        g = self.remision(s, [{"material": self.cable.id, "cantidad": "1"}])
        self.assertNotIn("quedo_pendiente", Registro.objects.get(objeto_id=g["id"], accion="GENERAR").cambios)


class SaldoYVersionDeLaSolicitudTests(Ayudas, APITestCase):
    """AUD-38: lo que cambia el despacho de la solicitud sube su versión y avisa a quien la ve."""

    def test_segunda_parcial_sube_la_version_avisa_y_un_cierre_con_saldo_viejo_choca(self):
        s = self.autorizada()
        self.remision(s, [{"material": self.cable.id, "cantidad": "4"}])
        vista = self.version_sol(s)  # alguien abre el detalle y ve 8.5 de cable pendientes
        with mock.patch("solicitudes.servicios.publicar") as pub:
            with self.captureOnCommitCallbacks(execute=True):
                self.remision(s, [{"material": self.cable.id, "cantidad": "3"}])
        self.assertIn(("solicitud.cambio", s["id"]), [(c.args[0], str(c.args[1])) for c in pub.call_args_list])
        self.assertGreater(self.version_sol(s), vista)
        self.assertEqual(self.cerrar(s, vista, "ya no").status_code, 409)
        self.assertEqual(self.cerrar(s, self.version_sol(s), "ya no").status_code, 200)

    def test_preparar_y_descartar_tambien_cambian_lo_que_se_puede_cerrar(self):
        s = self.autorizada()
        self.remision(s, [{"material": self.cable.id, "cantidad": "1"}])
        v0 = self.version_sol(s)
        d = self.abrir(s)  # con una preparación abierta no se puede cerrar
        v1 = self.version_sol(s)
        self.assertGreater(v1, v0)
        self.como(self.alm).post(f"/api/despachos/{d['id']}/descartar/", {"version": d["version"]}, format="json")
        self.assertGreater(self.version_sol(s), v1)
        self.assertEqual(Solicitud.objects.get(pk=s["id"]).estado, E.EN_PROCESO_DESPACHO)

    def test_despachar_avisa_al_detalle_sin_subir_la_version(self):
        s = self.autorizada()
        g = self.remision(s, [{"material": self.cable.id, "cantidad": "1"}])
        v = self.version_sol(s)
        with mock.patch("solicitudes.servicios.publicar") as pub:
            self.como(self.alm).post(
                f"/api/despachos/{g['id']}/despachar/", {"version": g["version"], "conductor": "Ana"}, format="json"
            )
        self.assertIn("solicitud.cambio", [c.args[0] for c in pub.call_args_list])
        self.assertEqual(self.version_sol(s), v)


class VersionVigenteTests(Ayudas, APITestCase):
    """AUD-41: invariantes para las versiones del #44 (se simula una versión 2 guardada; la operación no existe)."""

    def version_2(self, rem_id, elementos):
        rem = Remision.objects.get(pk=rem_id)
        v1 = rem.vigente
        v1.vigente = False
        v1.save()
        v2 = VersionRemision.objects.create(remision=rem, numero=2, motivo="prueba", creada_por=self.alm)
        for i, (m, c) in enumerate(elementos):
            ElementoRemision.objects.create(version=v2, material=m, cantidad=Decimal(c), orden=i)
        return v1, v2

    def test_una_remision_cuenta_una_vez_con_su_version_vigente(self):
        s = self.autorizada()
        g = self.remision(
            s, [{"material": self.cable.id, "cantidad": "5.25"}, {"material": self.tubo.id, "cantidad": "1"}]
        )
        antes = VersionRemision.objects.get(remision_id=g["id"]).contenido
        v1, _ = self.version_2(g["id"], [(self.cable, "2.75")])
        saldo = self.como(self.alm).get(f"/api/despachos/saldo/?solicitud={s['id']}").json()["elementos"]
        self.assertEqual(
            [(f["codigo"], f["enviado"], f["pendiente"]) for f in saldo],
            [("100", "2.75", "9.75"), ("200", "0.00", "4.00")],
        )
        lista = self.como(self.alm).get(f"/api/despachos/?solicitud={s['id']}").json()
        self.assertEqual((lista.get("results", lista))[0]["total_elementos"], 1)  # los de la vigente
        # La versión original se conserva con su foto y su columna P
        v1.refresh_from_db()
        self.assertEqual(v1.contenido, antes)
        self.assertEqual([str(e.pendiente) for e in v1.elementos.order_by("orden")], ["7.25", "3.00"])

    def test_no_puede_haber_dos_versiones_vigentes(self):
        s = self.autorizada()
        g = self.remision(s, [{"material": self.cable.id, "cantidad": "1"}])
        with self.assertRaises(IntegrityError), transaction.atomic():
            VersionRemision.objects.create(remision_id=g["id"], numero=2, creada_por=self.alm)

    def test_decimales_sin_perder_precision(self):
        s = self.autorizada()
        for c in ("0.25", "0.10", "0.05"):
            self.remision(s, [{"material": self.cable.id, "cantidad": c}])
        saldo = self.como(self.alm).get(f"/api/despachos/saldo/?solicitud={s['id']}").json()["elementos"]
        self.assertEqual((saldo[0]["enviado"], saldo[0]["pendiente"]), ("0.40", "12.10"))


class CatalogoDuranteLaPreparacionTests(Ayudas, APITestCase):
    """AUD-42: lo que cambia en el catálogo o en la configuración entre preparar y generar."""

    def test_unidad_que_deja_de_admitir_decimales_no_se_genera_y_no_gasta_numero(self):
        s = self.autorizada()
        d = self.editar(self.abrir(s), [{"material": self.cable.id, "cantidad": "2.5"}])
        mt = Unidad.objects.get(codigo="MT")
        mt.admite_decimales = False
        mt.save()
        antes = estado_consecutivos()["remision"]["siguiente"]
        r = self.generar(d)
        self.assertEqual(r.status_code, 400, r.content)
        self.assertIn("ya no admite decimales", str(r.json()))
        self.assertEqual(estado_consecutivos()["remision"]["siguiente"], antes)
        self.assertEqual(Remision.objects.get(pk=d["id"]).estado, "EN_PREPARACION")

    def test_material_archivado_despues_de_preparar_se_puede_generar(self):
        s = self.autorizada()
        d = self.abrir(s)
        self.tubo.activo = False
        self.tubo.save()
        self.assertEqual(self.generar(d).status_code, 200)  # misma regla que al editar: ya estaba en la copia

    def test_apagar_la_remision_manual_con_una_segunda_preparacion_abierta(self):
        s = self.autorizada()
        self.remision(s, [{"material": self.cable.id, "cantidad": "1"}])
        d = self.abrir(s)
        e = Empresa.actual()
        e.remision_manual = False
        e.save()
        r = self.generar(d)
        self.assertEqual((r.status_code, r.json()["codigo"]), (409, "remision_manual"))

    def test_proyecto_archivado_despues_de_preparar(self):
        # Sin regla documentada que lo impida: la remisión se genera y conserva el proyecto de la solicitud (D21)
        s = self.autorizada()
        d = self.abrir(s)
        self.p.archivado = True
        self.p.save()
        r = self.generar(d)
        self.assertEqual((r.status_code, r.json()["solicitud_datos"]["proyecto_nombre"]), (200, "Obra"))


class ALaVezTests(Ayudas, TransactionTestCase):
    """AUD-43 en adelante: operaciones simultáneas con PostgreSQL real (dos hilos, dos conexiones)."""

    def test_doble_clic_en_generar_gasta_un_solo_numero(self):
        s = self.autorizada()
        d = self.abrir(s)
        antes = estado_consecutivos()["remision"]["siguiente"]
        codigos = en_hilos(lambda: self.generar(d).status_code, lambda: self.generar(d, u=self.alm2).status_code)
        self.assertEqual(sorted(codigos), [200, 409])
        self.assertEqual(estado_consecutivos()["remision"]["siguiente"], antes + 1)

    def test_generar_y_cerrar_a_la_vez_quedan_coherentes(self):
        s = self.autorizada()
        self.remision(s, [{"material": self.cable.id, "cantidad": "1"}])
        d = self.abrir(s)
        v = self.version_sol(s)
        codigos = en_hilos(lambda: self.generar(d).status_code, lambda: self.cerrar(s, v, "x").status_code)
        # Con la preparación abierta el cierre no pasa; y si la generación ganó, la versión ya cambió
        self.assertIn(codigos[1], (400, 409))
        self.assertEqual(codigos[0], 200)
        self.assertEqual(Solicitud.objects.get(pk=s["id"]).estado, E.EN_PROCESO_DESPACHO)

    def test_despachar_desde_dos_dispositivos(self):
        s = self.autorizada()
        g = self.remision(s, [{"material": self.cable.id, "cantidad": "1"}])

        def despachar(nombre, u):
            return lambda: (
                self.como(u)
                .post(
                    f"/api/despachos/{g['id']}/despachar/",
                    {"version": g["version"], "conductor": nombre},
                    format="json",
                )
                .status_code
            )

        self.assertEqual(sorted(en_hilos(despachar("Ana", self.alm), despachar("Luis", self.alm2))), [200, 409])
        self.assertEqual(Registro.objects.filter(objeto_id=g["id"], accion="DESPACHAR").count(), 1)

    def test_descartar_mientras_otro_edita(self):
        s = self.autorizada()
        d = self.abrir(s)
        codigos = en_hilos(
            lambda: (
                self.como(self.alm)
                .post(f"/api/despachos/{d['id']}/descartar/", {"version": d["version"]}, format="json")
                .status_code
            ),
            lambda: (
                self.como(self.alm2)
                .patch(
                    f"/api/despachos/{d['id']}/",
                    {"version": d["version"], "elementos": [{"material": self.cable.id, "cantidad": "1"}]},
                    format="json",
                )
                .status_code
            ),
        )
        # Uno solo gana: si descartó primero, la edición ya no la encuentra (404); si editó primero, el descarte
        # choca con la versión (409). Nunca se aplican los dos
        self.assertIn(sorted(codigos), ([200, 404], [200, 409]))
