"""La matriz de docs/diseno/03-permisos.md, preguntada a la API con cada perfil (D26, #196). Datos sintéticos."""

import uuid

from rest_framework.test import APITestCase

from auditoria.models import Registro
from recepcion.tests import FIRMA, Base
from remisiones.models import Remision
from solicitudes.models import Solicitud

from .permisos import ADMIN, ALMACEN, DIRECTOR, LIDER, OPERATIVO, PERFILES

TODOS = set(PERFILES)
GESTION = {LIDER, ADMIN}
# Rutas que no necesitan un registro: (método, ruta, quién puede). Quien puede recibe otra cosa (200, 400, 404…)
RUTAS = [
    ("get", "usuarios/", GESTION),
    ("post", "usuarios/", GESTION),
    ("patch", "usuarios/999999/", GESTION),
    ("delete", "usuarios/999999/", GESTION),
    ("post", "usuarios/999999/activar/", GESTION),
    ("post", "usuarios/999999/desactivar/", GESTION),
    ("post", "usuarios/999999/restablecer-clave/", GESTION),
    ("post", "materiales/", GESTION),
    ("patch", "materiales/999999/", GESTION),
    ("post", "catalogo/importar/", GESTION),
    ("post", "clientes/", GESTION),
    ("patch", "clientes/999999/", GESTION),
    ("post", "proyectos/", GESTION),
    ("patch", "proyectos/999999/", GESTION),
    ("patch", "configuracion/", {ADMIN}),
    ("put", "configuracion/logo/", {ADMIN}),
    ("get", "consecutivos/", {ADMIN}),
    ("post", "consecutivos/", {ADMIN}),
    ("post", "unidades/", {ADMIN}),
    ("patch", "unidades/999999/", {ADMIN}),
    ("get", "exportar/", {ADMIN}),
    ("get", "bitacora/", {LIDER, DIRECTOR, ADMIN}),
    ("get", "reportes/consolidado/", TODOS - {OPERATIVO}),
    ("get", "despachos/", TODOS),  # al operativo le llegan solo las suyas (AUD-106)
    ("post", "solicitudes/", {OPERATIVO}),
    ("post", "despachos/", {ALMACEN}),
]


class MatrizPorLaApiTests(Base, APITestCase):
    def setUp(self):
        super().setUp()
        # Con op2: la solicitud no es suya, que es el caso difícil para el operativo
        self.de = {OPERATIVO: self.op2, ALMACEN: self.alm, LIDER: self.lider, DIRECTOR: self.dir, ADMIN: self.admin}

    def pedir(self, perfil, metodo, ruta, datos=None):
        return getattr(self.como(self.de[perfil]), metodo)("/api/" + ruta, datos or {}, format="json").status_code

    def test_rutas_sin_registro(self):
        for metodo, ruta, pueden in RUTAS:
            for perfil in PERFILES:
                with self.subTest(perfil=perfil, ruta=f"{metodo} {ruta}"):
                    self.assertEqual(self.pedir(perfil, metodo, ruta) == 403, perfil not in pueden)

    def negar(self, objeto, casos):
        """Cada acción con datos correctos, por quien no puede: 403 (o 404 si ni la ve) y nada cambia."""
        antes = type(objeto).objects.filter(pk=objeto.pk).values().get()
        registros = Registro.objects.count()
        for metodo, ruta, datos, pueden in casos:
            for perfil in TODOS - pueden:
                with self.subTest(perfil=perfil, ruta=ruta):
                    datos = {"version": objeto.version, **datos}
                    self.assertIn(self.pedir(perfil, metodo, ruta, datos), (403, 404))
        self.assertEqual(type(objeto).objects.filter(pk=objeto.pk).values().get(), antes)
        self.assertEqual(Registro.objects.count(), registros)

    def test_acciones_sobre_una_solicitud_en_revision(self):
        c = self.como(self.op)
        cuerpo = {
            "id": str(uuid.uuid4()),
            "proyecto": self.p.id,
            "fecha_requerida": "2030-02-01",
            "elementos": [{"material": self.cable.id, "cantidad": "3"}],
        }
        s = c.post("/api/solicitudes/", cuerpo, format="json").json()
        r = c.post(f"/api/solicitudes/{s['id']}/enviar/", {"version": s["version"]}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        ruta = f"solicitudes/{s['id']}/"
        self.negar(
            Solicitud.objects.get(pk=s["id"]),
            [
                ("patch", ruta, {"observaciones": "Otra"}, {LIDER}),
                ("post", ruta + "devolver/", {"motivo": "Falta algo"}, {LIDER}),
                ("post", ruta + "aprobar-revision/", {"firma": FIRMA}, {LIDER}),
                ("post", ruta + "firmar/", {"firma": FIRMA}, {LIDER, DIRECTOR}),
                ("post", ruta + "aprobacion-cliente/", {}, {LIDER}),
                ("post", ruta + "cancelar/", {"motivo": "Ya no"}, {LIDER, ADMIN}),
                ("get", ruta + "historial/", {}, {LIDER, DIRECTOR, ADMIN}),
            ],
        )

    def test_acciones_sobre_una_remision(self):
        s = self.autorizada()
        elementos = [{"material": self.cable.id, "cantidad": "2"}]
        d = self.editar(self.abrir(s), elementos)
        ruta = f"despachos/{d['id']}/"
        self.negar(
            Remision.objects.get(pk=d["id"]),
            [
                ("patch", ruta, {"elementos": elementos}, {ALMACEN}),
                ("post", ruta + "generar/", {"es_ultima": False}, {ALMACEN}),
                ("post", ruta + "descartar/", {}, {ALMACEN}),
            ],
        )
        g = self.generar(d).json()
        self.negar(Remision.objects.get(pk=g["id"]), [("post", ruta + "despachar/", {"conductor": "Luis"}, {ALMACEN})])
        self.como(self.alm).post(
            f"/api/{ruta}despachar/", {"version": g["version"], "conductor": "Luis"}, format="json"
        )
        q = self.escanear(g).json()
        recepcion = {
            "id": str(uuid.uuid4()),
            "remision": g["id"],
            "version": q["version"],
            "firmada_en": "2030-01-06T15:00:00-05:00",
            "elementos": [{"elemento": e["id"], "resultado": "RECIBIDO"} for e in q["elementos"]],
            "firma": FIRMA,
        }
        self.negar(
            Remision.objects.get(pk=g["id"]),
            [
                ("post", ruta + "modificar/", {"motivo": "Cambio", "elementos": elementos}, {ALMACEN}),
                ("post", ruta + "anular/", {"motivo": "Error"}, {ALMACEN, LIDER, ADMIN}),
                ("post", ruta + "no-entregada/", {"motivo": "Nadie recibió"}, {ALMACEN, LIDER}),
                ("get", ruta + "historial/", {}, {LIDER, DIRECTOR, ADMIN}),
                ("get", ruta + "pdf/", {}, TODOS - {OPERATIVO}),
                ("post", "recepciones/", recepcion, {OPERATIVO}),
            ],
        )
