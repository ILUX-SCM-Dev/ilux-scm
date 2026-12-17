"""Revisión de la líder (#34) y autorización con firma (#35): historial de cambios con antes y después."""

import shutil
import tempfile
import uuid

from django.test import override_settings
from rest_framework.test import APIClient, APITestCase

from catalogo.models import Grupo, Material
from cuentas.permisos import ADMIN, ALMACEN, DIRECTOR, LIDER, OPERATIVO
from cuentas.pruebas import usuario
from proyectos.pruebas import proyecto
from remisiones.tests import png_b64

TMP = tempfile.mkdtemp(prefix="scm-rev-")


@override_settings(MEDIA_ROOT=TMP)
class RevisionTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.op = usuario("op", OPERATIVO)
        cls.lider = usuario("lider", LIDER, first_name="Laura")
        cls.dir = usuario("dir", DIRECTOR)
        cls.admin = usuario("adm", ADMIN)
        cls.alm = usuario("alm", ALMACEN)
        g = Grupo.objects.create(nombre="G")
        cls.cable = Material.objects.create(codigo="100", nombre="Cable", grupo=g, unidad="MT")
        cls.p = proyecto("Obra")

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TMP, ignore_errors=True)

    def como(self, u):
        c = APIClient()
        c.force_authenticate(u)
        return c

    def enviada(self, **kw):
        c = self.como(self.op)
        sid = str(uuid.uuid4())
        c.post(
            "/api/solicitudes/",
            {
                "id": sid,
                "proyecto": self.p.id,
                "fecha_requerida": "2030-01-10",
                "elementos": [{"material": self.cable.id, "cantidad": "3"}],
                **kw,
            },
            format="json",
        )
        return c.post(f"/api/solicitudes/{sid}/enviar/", {"version": 1}, format="json").json()

    def test_historial_con_antes_y_despues_de_lo_que_cambio_la_lider(self):
        s = self.enviada()
        r = self.como(self.lider).patch(
            f"/api/solicitudes/{s['id']}/",
            {"version": s["version"], "elementos": [{"material": self.cable.id, "cantidad": "5"}], "tecnicos": 2},
            format="json",
        )
        self.assertEqual(r.status_code, 200, r.content)
        h = self.como(self.lider).get(f"/api/solicitudes/{s['id']}/historial/").json()
        self.assertEqual([x["accion"] for x in h], ["CREAR", "CAMBIAR_ESTADO", "MODIFICAR"])
        cambio = h[-1]
        self.assertEqual(cambio["usuario_nombre"], "Laura")
        self.assertEqual(cambio["cambios"]["elementos"], [["100 × 3"], ["100 × 5"]])
        self.assertEqual(cambio["cambios"]["tecnicos"], [None, 2])
        self.assertNotIn("ip", cambio)

    def test_historial_solo_para_quien_ve_la_bitacora(self):
        s = self.enviada()
        for u, codigo in ((self.lider, 200), (self.dir, 200), (self.admin, 200), (self.op, 404), (self.alm, 404)):
            self.assertEqual(self.como(u).get(f"/api/solicitudes/{s['id']}/historial/").status_code, codigo, u.username)

    def test_la_firma_del_director_la_ven_lider_director_y_admin(self):
        s = self.enviada()
        lid = self.como(self.lider)
        lid.post(f"/api/solicitudes/{s['id']}/aprobar-revision/", {"version": s["version"]}, format="json")
        v = lid.get(f"/api/solicitudes/{s['id']}/").json()["version"]
        r = self.como(self.dir).post(
            f"/api/solicitudes/{s['id']}/firmar/", {"version": v, "firma": png_b64()}, format="json"
        )
        self.assertEqual(r.json()["estado"], "AUTORIZADA")
        url = r.json()["autorizaciones"][0]["firma_url"]
        for u in (self.lider, self.dir, self.admin):
            resp = self.como(u).get(url)
            self.assertEqual((resp.status_code, resp["Content-Type"]), (200, "image/png"))
        # El operativo ve que está autorizada y por quién, pero no la imagen (D1)
        d = self.como(self.op).get(f"/api/solicitudes/{s['id']}/").json()
        self.assertEqual(d["autorizaciones"][0]["tipo"], DIRECTOR)
        self.assertNotIn("firma_url", d["autorizaciones"][0])
        self.assertEqual(self.como(self.op).get(url).status_code, 404)
