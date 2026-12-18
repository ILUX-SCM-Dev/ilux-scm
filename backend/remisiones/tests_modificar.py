"""#44 (D7, D29): modificar con versión nueva, anular y "pendiente de entrega". Datos sintéticos."""

from unittest import mock

from rest_framework.test import APITestCase

from auditoria.models import Registro
from configuracion.consecutivos import estado as estado_consecutivos
from notificaciones.models import Notificacion
from solicitudes.models import Solicitud

from .models import VersionRemision
from .tests_auditoria4 import Ayudas

E = Solicitud.Estado


class Base44(Ayudas):
    def accion(self, g, que, datos, u=None):
        return self.como(u or self.alm).post(
            f"/api/despachos/{g['id']}/{que}/", {"version": g["version"], **datos}, format="json"
        )

    def modificar(self, g, elementos, motivo="Llegó otra cantidad", u=None):
        return self.accion(g, "modificar", {"elementos": elementos, "motivo": motivo}, u)


class ModificarTests(Base44, APITestCase):
    def test_version_nueva_con_motivo_la_anterior_intacta_y_el_saldo_cuenta_la_nueva(self):
        s = self.autorizada()
        g = self.remision(s, [{"material": self.cable.id, "cantidad": "5.25"}])
        self.assertIn("modificar", g["acciones"])
        r = self.modificar(
            g, [{"material": self.cable.id, "cantidad": "2"}, {"material": self.tubo.id, "cantidad": "1"}]
        )
        self.assertEqual(r.status_code, 200, r.content)
        m = r.json()
        self.assertEqual((m["numero_texto"], m["version_vigente"], m["estado"]), (g["numero_texto"], 2, "GENERADA"))
        self.assertEqual([v["numero"] for v in m["versiones"]], [2, 1])
        self.assertEqual(m["versiones"][0]["motivo"], "Llegó otra cantidad")
        self.assertEqual([e["cantidad"] for e in m["versiones"][1]["elementos"]], ["5.25"])  # la 1 tal cual
        self.assertEqual(
            [(e["codigo"], e["cantidad"], e["pendiente"]) for e in m["elementos"]],
            [("100", "2.00", "10.50"), ("200", "1.00", "3.00")],
        )
        v1 = VersionRemision.objects.get(remision_id=g["id"], numero=1)
        self.assertFalse(v1.vigente)
        self.assertEqual(str(v1.elementos.get().pendiente), "7.25")  # su columna P no cambia
        saldo = self.como(self.alm).get(f"/api/despachos/saldo/?solicitud={s['id']}").json()["elementos"]
        self.assertEqual([f["enviado"] for f in saldo], ["2.00", "1.00"])
        reg = Registro.objects.get(objeto_id=g["id"], accion="MODIFICAR", detalle="Llegó otra cantidad")
        self.assertEqual(reg.cambios["version"], [1, 2])
        n = Notificacion.objects.get(tipo="remision.modificada")
        self.assertEqual((n.destinatario, n.objeto_id), (self.op, s["id"]))

    def test_reglas(self):
        s = self.autorizada()
        g = self.remision(s, [{"material": self.cable.id, "cantidad": "1"}])
        uno = [{"material": self.cable.id, "cantidad": "2"}]
        self.assertEqual(self.modificar(g, uno, motivo="  ").status_code, 400)  # motivo obligatorio
        self.assertEqual(self.modificar(g, []).json()["codigo"], "validacion")  # vacía: se anula
        self.assertEqual(self.modificar(g, [{"material": self.cable.id, "cantidad": "1"}]).status_code, 400)  # igual
        self.assertEqual(self.modificar(g, uno, u=self.lider).status_code, 403)  # solo almacén (D7)
        self.assertEqual(
            self.accion({**g, "version": 99}, "modificar", {"elementos": uno, "motivo": "x"}).status_code, 409
        )
        # Una preparación se edita, no se modifica
        p = self.abrir(s)
        self.assertEqual(self.modificar(p, uno).json()["codigo"], "estado")

    def test_despachada_conserva_el_conductor_y_la_remisionada_no_se_reabre(self):
        s = self.autorizada()
        g = self.remision(
            s,
            [{"material": self.cable.id, "cantidad": "12.5"}, {"material": self.tubo.id, "cantidad": "4"}],
            es_ultima=True,
        )
        d = self.accion(g, "despachar", {"conductor": "Ana"}).json()
        r = self.modificar(
            d, [{"material": self.cable.id, "cantidad": "10"}, {"material": self.tubo.id, "cantidad": "4"}]
        )
        self.assertEqual((r.json()["estado"], r.json()["conductor"]), ("DESPACHADA", "Ana"))
        self.assertEqual(Solicitud.objects.get(pk=s["id"]).estado, E.REMISIONADA)  # pendiente con ILUX: no se reabre
        saldo = self.como(self.alm).get(f"/api/despachos/saldo/?solicitud={s['id']}").json()["elementos"]
        self.assertEqual(saldo[0]["pendiente"], "2.50")


class AnularTests(Base44, APITestCase):
    def test_anular_con_motivo_deja_de_sumar_y_no_libera_el_numero(self):
        s = self.autorizada()
        g = self.remision(s, [{"material": self.cable.id, "cantidad": "5"}])
        siguiente = estado_consecutivos()["remision"]["siguiente"]
        self.assertEqual(self.accion(g, "anular", {"motivo": " "}).status_code, 400)
        r = self.accion(g, "anular", {"motivo": "Se generó con la obra equivocada"}, u=self.lider)
        self.assertEqual(r.status_code, 200, r.content)
        a = r.json()
        self.assertEqual((a["estado"], a["numero_texto"], a["acciones"]), ("ANULADA", g["numero_texto"], []))
        self.assertEqual(a["motivo_anulacion"], "Se generó con la obra equivocada")
        self.assertEqual(estado_consecutivos()["remision"]["siguiente"], siguiente)
        saldo = self.como(self.alm).get(f"/api/despachos/saldo/?solicitud={s['id']}").json()["elementos"]
        self.assertEqual(saldo[0]["enviado"], "0.00")
        g2 = self.remision(s, [{"material": self.cable.id, "cantidad": "1"}])
        self.assertNotEqual(g2["numero"], g["numero"])
        self.assertTrue(Registro.objects.filter(objeto_id=g["id"], accion="ANULAR").exists())
        destinos = set(
            Notificacion.objects.filter(tipo="remision.anulada").values_list("destinatario__username", flat=True)
        )
        self.assertTrue({self.op.username, self.alm.username} <= destinos)

    def test_permisos_y_estados(self):
        s = self.autorizada()
        g = self.remision(s, [{"material": self.cable.id, "cantidad": "1"}])
        self.assertEqual(self.accion(g, "anular", {"motivo": "x"}, u=self.op).status_code, 403)
        a = self.accion(g, "anular", {"motivo": "x"}).json()
        self.assertEqual(self.accion(a, "anular", {"motivo": "x"}).json()["codigo"], "estado")
        self.assertEqual(self.accion(a, "despachar", {"conductor": "Ana"}).json()["codigo"], "estado")
        self.assertEqual(self.modificar(a, [{"material": self.cable.id, "cantidad": "2"}]).json()["codigo"], "estado")


class NoEntregadaTests(Base44, APITestCase):
    def test_despachada_que_no_llego_y_volver_a_despachar(self):
        s = self.autorizada()
        g = self.remision(s, [{"material": self.cable.id, "cantidad": "1"}])
        self.assertEqual(self.accion(g, "no-entregada", {"motivo": "x"}).json()["codigo"], "estado")  # aún no salió
        d = self.accion(g, "despachar", {"conductor": "Ana"}).json()
        self.assertIn("no_entregada", d["acciones"])
        self.assertEqual(self.accion(d, "no-entregada", {"motivo": ""}).status_code, 400)
        self.assertEqual(self.accion(d, "no-entregada", {"motivo": "x"}, u=self.op).status_code, 403)
        r = self.accion(d, "no-entregada", {"motivo": "Accidente en la vía"}, u=self.lider)
        self.assertEqual(r.status_code, 200, r.content)
        p = r.json()
        self.assertEqual((p["estado"], p["motivo_no_entrega"]), ("PENDIENTE_ENTREGA", "Accidente en la vía"))
        saldo = self.como(self.alm).get(f"/api/despachos/saldo/?solicitud={s['id']}").json()["elementos"]
        self.assertEqual(saldo[0]["enviado"], "1.00")  # sigue sumando: salió de bodega
        destinos = set(
            Notificacion.objects.filter(tipo="remision.pendiente_entrega").values_list(
                "destinatario__username", flat=True
            )
        )
        self.assertTrue({self.op.username, self.alm.username, self.lider.username} <= destinos)
        # Q4 (propuesta): vuelve a despacharse con otro conductor; la bitácora guarda el anterior
        r2 = self.accion(p, "despachar", {"conductor": "Luis"})
        self.assertEqual((r2.json()["estado"], r2.json()["conductor"]), ("DESPACHADA", "Luis"))
        reg = Registro.objects.filter(objeto_id=g["id"], accion="DESPACHAR").order_by("pk").last()
        self.assertEqual(reg.cambios["conductor"], ["Ana", "Luis"])
        self.assertEqual(reg.cambios["estado"], ["Pendiente de entrega", "Despachada"])

    def test_avisos_en_vivo_de_la_solicitud(self):
        s = self.autorizada()
        g = self.remision(s, [{"material": self.cable.id, "cantidad": "1"}])
        with mock.patch("solicitudes.servicios.publicar") as pub:
            self.accion(g, "anular", {"motivo": "x"})
        self.assertIn("solicitud.cambio", [c.args[0] for c in pub.call_args_list])
