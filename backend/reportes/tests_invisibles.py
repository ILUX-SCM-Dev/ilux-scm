"""AUD-130: un carácter invisible pegado de Word (`\\x0b`) no impide ningún Excel. Datos sintéticos."""

from io import BytesIO

from openpyxl import load_workbook
from rest_framework.test import APITestCase

from auditoria.models import Registro
from auditoria.servicios import registrar
from catalogo.models import Material
from configuracion.models import Empresa
from cuentas.permisos import LIDER
from cuentas.pruebas import usuario
from proyectos.models import Proyecto
from recepcion.models import Recepcion, RecepcionElemento
from recepcion.tests import Base
from remisiones.models import ElementoRemision, Remision, VersionRemision
from solicitudes.models import ActividadSolicitud, Solicitud

VT = "\x0b"
RARO = f"uno{VT}dos\x01"


class ExcelConInvisiblesTests(Base, APITestCase):
    """Lo que ya estaba guardado desde antes: se escribe directo en la base, sin pasar por la entrada."""

    def setUp(self):
        super().setUp()
        # Cancelar y anular dejan el motivo también en la bitácora, que no se edita
        cancelada = self.autorizada()
        Solicitud.objects.filter(pk=cancelada["id"]).update(estado="CANCELADA", motivo_cancelacion=RARO)
        registrar(Registro.Accion.ANULAR, usuario=self.lider, objeto=self.p, detalle=RARO)
        Material.objects.filter(pk=self.cable.pk).update(nombre=RARO)
        Proyecto.objects.filter(pk=self.p.pk).update(nombre=RARO)
        self.sol, d = self.despachada()
        q = self.escanear(d).json()
        r, _ = self.recibir(
            q,
            [
                {"elemento": e["id"], "resultado": "NOVEDAD", "recibido": "1", "novedad": "x", "observacion": "x"}
                for e in q["elementos"]
            ],
        )
        self.assertEqual(r.status_code, 201, r.content[:300])
        self.rem = Remision.objects.get(pk=d["id"])
        self.cancelada = cancelada
        Solicitud.objects.filter(pk=self.sol["id"]).update(observaciones=RARO)
        ActividadSolicitud.objects.create(solicitud_id=self.sol["id"], descripcion=RARO)
        Remision.objects.filter(pk=self.rem.pk).update(conductor=RARO, motivo_anulacion=RARO, motivo_no_entrega=RARO)
        RecepcionElemento.objects.update(novedad=RARO)
        ElementoRemision.objects.update(observacion=RARO)
        for v in VersionRemision.objects.exclude(contenido=None):
            v.contenido["elementos"][0]["observacion"] = RARO
            VersionRemision.objects.filter(pk=v.pk).update(contenido=v.contenido, motivo=RARO)
        for a in Solicitud.objects.get(pk=self.sol["id"]).autorizaciones.all():
            a.contenido.update(observaciones=RARO, actividades=[RARO])
            type(a).objects.filter(pk=a.pk).update(contenido=a.contenido)
        Empresa.objects.filter(pk=1).update(nombre=f"Empresa{VT}Uno")

    def test_todos_los_excel_salen_y_dicen_lo_mismo_con_un_espacio(self):
        rec = Recepcion.objects.get(remision=self.rem)
        for ruta, quien in (
            (f"/api/solicitudes/{self.sol['id']}/excel/", self.lider),
            (f"/api/solicitudes/{self.cancelada['id']}/excel/", self.lider),
            (f"/api/despachos/{self.rem.pk}/excel/", self.alm),
            (f"/api/recepciones/{rec.pk}/excel/", self.alm),
            ("/api/reportes/consolidado/", self.alm),
            ("/api/exportar/", self.admin),
        ):
            with self.subTest(ruta=ruta):
                r = self.como(quien).get(ruta)
                self.assertEqual(r.status_code, 200)
                wb = load_workbook(BytesIO(r.content))
                textos = [str(c) for h in wb for f in h.iter_rows(values_only=True) for c in f if c is not None]
                self.assertTrue(any("uno dos" in t for t in textos))


class EntradaTests(Base, APITestCase):
    def test_al_guardar_se_vuelve_salto_de_linea_y_los_demas_espacio(self):
        r = self.como(self.lider).post("/api/clientes/", {"nombre": "Ana\x01Uno", "nit": ""}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["nombre"], "Ana Uno")
        s = self.autorizada()
        c = self.como(self.lider).post(
            f"/api/solicitudes/{s['id']}/cancelar/",
            {"motivo": f"Se cambió{VT}la obra\tnorte\ny ya", "version": s["version"]},
            format="json",
        )
        self.assertEqual(c.status_code, 200, c.content)
        self.assertEqual(Solicitud.objects.get(pk=s["id"]).motivo_cancelacion, "Se cambió\nla obra\tnorte\ny ya")

    def test_el_nulo_se_sigue_rechazando(self):
        r = self.como(self.lider).post("/api/clientes/", {"nombre": "a\x00b"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_las_contrasenas_no_se_tocan(self):
        u = usuario("clara", LIDER, f"Clave{VT}rara-2030")
        r = self.client.post(
            "/api/auth/login/", {"username": "clara", "password": f"Clave{VT}rara-2030"}, format="json"
        )
        self.assertEqual(r.status_code, 200, r.content)
        datos = {"actual": f"Clave{VT}rara-2030", "nueva": f"Otra{VT}clave-2031"}
        self.assertEqual(self.como(u).post("/api/auth/cambiar-clave/", datos, format="json").status_code, 200)
        u.refresh_from_db()
        self.assertTrue(u.check_password(f"Otra{VT}clave-2031"))

    def test_el_importador_igual(self):
        f = BytesIO(f'codigo,nombre,grupo,unidad\n777,Cinta\x01roja,G,UND\n778,"Tubo{VT}azul",G,UND'.encode())
        f.name = "cat.csv"
        r = self.como(self.lider).post("/api/catalogo/importar/", {"archivo": f}, format="multipart")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(Material.objects.get(codigo="777").nombre, "CINTA ROJA")  # en mayúscula desde AUD-137
        self.assertEqual(Material.objects.get(codigo="778").nombre, "TUBO\nAZUL")
