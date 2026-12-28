"""Lo que la matriz promete y la API negaba: AUD-106 (remisiones del operativo), AUD-107 (cancelada que almacén ya había
recibido) y AUD-109 (escanear una remisión sin despachar). Datos sintéticos."""

from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied as SinPermiso
from rest_framework.exceptions import PermissionDenied
from rest_framework.test import APITestCase

from cuentas.permisos import OPERATIVO
from cuentas.pruebas import usuario
from notificaciones.models import Notificacion
from remisiones import despacho
from remisiones.models import Remision
from solicitudes.models import Solicitud

from .tests import FIRMA, Base


class RemisionesDelOperativoTests(Base, APITestCase):
    def ids(self, u, filtro=""):
        return {r["id"] for r in self.como(u).get(f"/api/despachos/{filtro}").json()["results"]}

    def test_ve_las_de_sus_solicitudes_con_conductor_estado_y_pdf_y_sin_acciones(self):
        s, d = self.despachada()
        fila = self.como(self.op).get(f"/api/despachos/?solicitud={s['id']}").json()["results"][0]
        self.assertEqual((fila["id"], fila["conductor"], fila["estado"]), (d["id"], "Luis", "DESPACHADA"))
        det = self.como(self.op).get(f"/api/despachos/{d['id']}/").json()
        self.assertEqual((det["numero_texto"], det["acciones"]), (d["numero_texto"], []))
        pdf = self.como(self.op).get(f"/api/despachos/{d['id']}/pdf/")
        self.assertEqual((pdf.status_code, pdf["Content-Type"]), (200, "application/pdf"))

    def test_no_ve_las_ajenas_y_ve_las_que_recibio(self):
        _, d = self.despachada()
        otro = usuario("op3", OPERATIVO)
        self.assertEqual(self.ids(otro), set())
        for ruta in ("", "pdf/", "excel/"):
            self.assertEqual(self.como(otro).get(f"/api/despachos/{d['id']}/{ruta}").status_code, 404, ruta)
        self.assertEqual(self.ids(self.op2), set())
        self.recibir(self.escanear(d).json())  # la recibe op2, que no la pidió
        self.assertEqual(self.ids(self.op2), {d["id"]})
        self.assertEqual(self.ids(otro), set())

    def test_no_ve_preparaciones_ni_puede_hacer_nada(self):
        s, d = self.despachada()
        p = self.abrir(s)
        self.assertEqual(self.ids(self.op), {d["id"]})
        self.assertEqual(self.ids(self.alm), {d["id"], p["id"]})
        self.assertEqual(self.como(self.op).get(f"/api/despachos/{p['id']}/").status_code, 404)
        c, v = self.como(self.op), d["version"]
        for accion, cuerpo in {
            "despachar": {"conductor": "Ana"},
            "modificar": {"motivo": "x", "elementos": [{"material": self.cable.id, "cantidad": "1"}]},
            "anular": {"motivo": "x"},
            "no-entregada": {"motivo": "x"},
            "generar": {},
            "descartar": {},
        }.items():
            r = c.post(f"/api/despachos/{d['id']}/{accion}/", {"version": v, **cuerpo}, format="json")
            self.assertEqual(r.status_code, 403, accion)
        r = c.patch(f"/api/despachos/{d['id']}/", {"version": v, "elementos": []}, format="json")
        self.assertEqual(r.status_code, 403)
        self.assertEqual(c.get(f"/api/despachos/{d['id']}/historial/").status_code, 404)  # la bitácora no es suya
        self.assertEqual(Remision.objects.get(pk=d["id"]).version, v)

    def test_la_regla_esta_en_el_servicio(self):
        _, d = self.despachada()
        for u in (self.alm, self.lider, self.dir, self.admin, self.op):
            self.assertEqual([str(r.pk) for r in despacho.visibles(u)], [d["id"]], u.username)
        for u in (usuario("sinperfil", None), AnonymousUser()):
            with self.assertRaises((PermissionDenied, SinPermiso)):
                despacho.visibles(u)


class CanceladaQueVioAlmacenTests(Base, APITestCase):
    def cancelar(self, sid):
        sol = Solicitud.objects.get(pk=sid)
        r = self.como(self.lider).post(
            f"/api/solicitudes/{sid}/cancelar/", {"version": sol.version, "motivo": "Se aplazó"}, format="json"
        )
        self.assertEqual(r.status_code, 200, r.content)

    def test_abre_en_solo_lectura_la_que_alcanzo_a_estar_autorizada(self):
        s = self.autorizada()
        self.cancelar(s["id"])
        aviso = Notificacion.objects.get(destinatario=self.alm, tipo="solicitud.cancelada")
        r = self.como(self.alm).get(f"/api/solicitudes/{aviso.objeto_id}/")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual((r.json()["estado"], r.json()["acciones"]), ("CANCELADA", []))
        self.assertEqual(self.abrir(s)["codigo"], "estado")  # no se puede despachar

    def test_la_que_nunca_llego_a_almacen_sigue_oculta(self):
        s = self.autorizada()
        nunca = Solicitud.objects.create(solicitante=self.op, proyecto=self.p, estado="EN_REVISION", numero="SOL-9")
        self.cancelar(nunca.pk)
        self.assertEqual(self.como(self.alm).get(f"/api/solicitudes/{nunca.pk}/").status_code, 404)
        self.cancelar(s["id"])
        ids = [x["id"] for x in self.como(self.alm).get("/api/solicitudes/?estado=CANCELADA").json()["results"]]
        self.assertEqual(ids, [s["id"]])


class EscanearSinDespacharTests(Base, APITestCase):
    def setUp(self):
        super().setUp()
        self.g = self.remision(self.autorizada(), [{"material": self.cable.id, "cantidad": "1"}])
        self.mios = Notificacion.objects.filter(destinatario=self.alm, tipo="remision.sin_despachar")

    def test_dice_que_hacer_y_la_regla_no_cambia(self):
        q = self.escanear(self.g).json()
        texto = "Almacén todavía no la ha marcado como despachada. Avísale y vuelve a escanear."
        self.assertEqual(q["no_recibible"], texto)
        r, _ = self.recibir(q, firma=FIRMA)
        self.assertEqual((r.status_code, r.json()["codigo"], r.json()["detail"]), (409, "estado", texto))

    def test_almacen_recibe_un_solo_aviso_por_remision(self):
        for _ in range(3):
            self.escanear(self.g)
        self.escanear(self.g, u=self.op)
        aviso = self.mios.get()
        self.assertEqual(aviso.objeto_id, self.g["id"])
        fila = self.como(self.alm).get("/api/notificaciones/").json()["results"][0]
        self.assertEqual(fila["numero"], f"Remisión {self.g['numero_texto']}")
        self.assertIn("no está marcada como despachada", fila["texto"])
        otra = self.remision(self.autorizada(), [{"material": self.cable.id, "cantidad": "1"}])
        self.escanear(otra)
        self.assertEqual(self.mios.count(), 2)

    def test_no_avisa_si_ya_salio_ni_si_la_abre_quien_no_recibe(self):
        self.escanear(self.g, u=self.alm)
        _, d = self.despachada()
        self.assertEqual(self.escanear(d).json()["no_recibible"], "")
        self.assertFalse(self.mios.exists())
