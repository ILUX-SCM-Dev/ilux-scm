"""Centro de avisos (#55, §13, D22): bandeja paginada, avisos de recepción y textos de todos los avisos guardados.
Datos sintéticos."""

import re
from pathlib import Path

from django.conf import settings
from rest_framework.test import APIClient, APITestCase

from cuentas.permisos import ALMACEN, OPERATIVO
from cuentas.pruebas import usuario
from recepcion.tests_soporte import Recibida
from remisiones.tests import png_b64
from solicitudes.models import Solicitud
from solicitudes.tests_auditoria import Base as BaseSolicitudes

from .models import Notificacion
from .serializers import TEXTOS


def como(u):
    c = APIClient()
    c.force_authenticate(u)
    return c


class BandejaTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.op = usuario("op", OPERATIVO)
        cls.otro = usuario("otro", ALMACEN)
        for i in range(55):
            n = Notificacion.objects.create(destinatario=cls.op, tipo="solicitud.devuelta", objeto_id=f"x{i}")
            if i < 20:
                Notificacion.objects.filter(pk=n.pk).update(leida_en=n.creada)
        Notificacion.objects.create(destinatario=cls.otro, tipo="solicitud.autorizada", objeto_id="ajena")

    def test_de_a_50_sin_repetir_y_solo_las_propias(self):
        c = como(self.op)
        p1 = c.get("/api/notificaciones/bandeja/").json()
        self.assertEqual((p1["count"], len(p1["results"]), p1["no_leidas"]), (55, 50, 35))
        self.assertTrue(p1["next"])
        p2 = c.get("/api/notificaciones/bandeja/?page=2").json()
        ids = [x["id"] for x in p1["results"] + p2["results"]]
        self.assertEqual(len(set(ids)), 55)
        self.assertNotIn("ajena", {x["objeto_id"] for x in p1["results"] + p2["results"]})
        self.assertEqual(p1["results"][0]["texto"], "Te devolvieron una solicitud para corregir")

    def test_sin_leer_y_leidas(self):
        c = como(self.op)
        sin = c.get("/api/notificaciones/bandeja/?estado=no_leidas").json()
        self.assertEqual(sin["count"], 35)
        self.assertTrue(all(x["leida_en"] is None for x in sin["results"]))
        leidas = c.get("/api/notificaciones/bandeja/?estado=leidas").json()
        self.assertEqual(leidas["count"], 20)
        self.assertTrue(all(x["leida_en"] for x in leidas["results"]))

    def test_un_estado_que_no_existe_y_sin_sesion(self):
        r = como(self.op).get("/api/notificaciones/bandeja/?estado=todas_las_del_mundo")
        self.assertEqual((r.status_code, r.json()["codigo"]), (400, "validacion"))
        self.assertIn("estado", r.json()["errores"])
        self.assertIn(APIClient().get("/api/notificaciones/bandeja/").status_code, (401, 403))

    def test_la_campana_sigue_igual(self):
        r = como(self.op).get("/api/notificaciones/").json()
        self.assertEqual((r["no_leidas"], len(r["results"])), (35, 50))
        self.assertEqual(set(r), {"no_leidas", "results"})


class AvisosDeRecepcionTests(Recibida, APITestCase):
    def avisos(self, tipo):
        return set(Notificacion.objects.filter(tipo=tipo).values_list("destinatario__username", flat=True))

    def test_recibida_sin_novedades_avisa_con_texto_y_numero(self):
        d, rec = self.recibida()
        self.assertEqual(
            self.avisos("remision.recibida"),
            {self.op.username, self.alm.username, self.alm2.username, self.lider.username},
        )
        self.assertFalse(self.avisos("remision.recibida_novedades"))
        n = como(self.op).get("/api/notificaciones/").json()["results"][0]
        self.assertEqual(n["texto"], "Se recibió una remisión en la obra")
        self.assertEqual(n["numero"], Solicitud.objects.get(pk=rec.remision.solicitud_id).numero)

    def test_con_novedades_es_otro_aviso(self):
        _, d = self.despachada()
        q = self.escanear(d).json()
        el = [{"elemento": e["id"], "resultado": "RECIBIDO"} for e in q["elementos"]]
        el[1] = {"elemento": q["elementos"][1]["id"], "resultado": "NOVEDAD", "recibido": "1", "novedad": "Partido"}
        res, _ = self.recibir(q, resultados=el)
        self.assertEqual(res.status_code, 201, res.content)
        self.assertIn(self.op.username, self.avisos("remision.recibida_novedades"))
        self.assertFalse(self.avisos("remision.recibida"))
        n = como(self.alm).get("/api/notificaciones/").json()["results"][0]
        self.assertEqual((n["texto"], bool(n["numero"])), ("Se recibió una remisión con novedades", True))


class AvisoDeAutorizadaTests(BaseSolicitudes):
    """#174: «Solicitud autorizada para almacén» le hablaba también a quien hizo la solicitud."""

    def autorizar(self, camino):
        if camino == "cotizacion":
            s = self.enviada(tipo_cotizacion=True)
            pasos = [(self.lider, "aprobar-revision", {"firma": png_b64()}), (self.lider, "aprobacion-cliente", {})]
        elif camino == "director":
            s = self.enviada()
            pasos = [(self.lider, "aprobar-revision", {}), (self.dir, "firmar", {"firma": png_b64()})]
        else:  # la líder aprueba y firma de una vez
            s = self.enviada()
            pasos = [(self.lider, "aprobar-revision", {"firma": png_b64()})]
        for u, accion, datos in pasos:
            r = self.accion(u, s, accion, **datos)
            self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["estado"], Solicitud.Estado.AUTORIZADA)
        return s

    def avisos(self, u):
        return [(n["tipo"], n["texto"], n["numero"]) for n in como(u).get("/api/notificaciones/").json()["results"]]

    def test_el_solicitante_ve_su_propio_texto(self):
        for camino in ("lider", "director", "cotizacion"):
            with self.subTest(camino=camino):
                Notificacion.objects.all().delete()
                s = self.autorizar(camino)
                avisos = self.avisos(self.op)
                self.assertIn(("solicitud.autorizada_solicitante", "Tu solicitud fue autorizada", s["numero"]), avisos)
                self.assertNotIn("solicitud.autorizada", [tipo for tipo, _, _ in avisos])
                self.assertFalse([texto for _, texto, _ in avisos if "almacén" in texto])

    def test_almacen_conserva_su_aviso(self):
        """De resguardo: Almacén sigue recibiendo el aviso de siempre, y solo ese."""
        s = self.autorizar("lider")
        avisos = self.avisos(self.alm)
        self.assertEqual(avisos, [("solicitud.autorizada", "Solicitud autorizada para almacén", s["numero"])])


class TextosTests(APITestCase):
    def test_todo_aviso_que_se_publica_tiene_texto(self):
        """De resguardo: un aviso guardado sin texto se ve en la campana como «remision.recibida» (pasó hasta el #55).
        Recorre el código de los módulos que publican y exige texto para cada tipo que no es de refresco."""
        base = Path(settings.BASE_DIR)
        literal = r'"((?:solicitud|remision)\.[a-z_]+)"'
        tipos = set()
        for app in ("solicitudes", "remisiones", "recepcion"):
            for archivo in (base / app).glob("*.py"):
                if archivo.name.startswith("tests"):
                    continue
                codigo = archivo.read_text(encoding="utf-8")
                tipos |= set(re.findall(r"publicar\(\s*" + literal, codigo))
                # publicar(tipo, ...) con `tipo = "a" if ... else "b"` en el mismo archivo
                for var in set(re.findall(r"publicar\(\s*([a-z_]+)\s*,", codigo)):
                    for linea in re.findall(rf"^\s*{var} = (.+)$", codigo, flags=re.M):
                        tipos |= set(re.findall(literal, linea))
        avisos = {t for t in tipos if not t.endswith(".cambio")}
        # La búsqueda sí encuentra lo que se publica, también en varias líneas o en una variable
        self.assertTrue({"solicitud.enviada", "remision.pendiente_entrega", "remision.recibida_novedades"} <= avisos)
        self.assertEqual(avisos - set(TEXTOS), set())
