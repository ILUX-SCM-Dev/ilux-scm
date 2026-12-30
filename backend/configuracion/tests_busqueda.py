"""AUD-121: buscar da lo mismo con o sin tildes, en todas las búsquedas del servidor y en el celular. Datos
sintéticos."""

import json
from io import BytesIO

from django.conf import settings
from django.db.models import Value
from openpyxl import load_workbook
from rest_framework.test import APITestCase

from auditoria.models import Registro
from auditoria.servicios import registrar
from catalogo.models import Material
from proyectos.models import Cliente, Proyecto
from proyectos.pruebas import proyecto
from recepcion.tests import Base
from remisiones.models import Remision
from solicitudes.models import Solicitud

from .busqueda import SinTildes, en_alguno, normalizar

# Los mismos casos que revisa el front en src/formato.test.js
CASOS = settings.BASE_DIR.parent / "frontend" / "src" / "pruebas" / "busqueda.json"


class BuscarSinTildesTests(Base, APITestCase):
    def setUp(self):
        super().setUp()
        # Uno con tildes, ñ, diéresis y %, y otro parecido que solo sale si «%» o «_» se toman como comodines
        self.p = proyecto("Estación de servicio Peñón 100%", cliente="Compañía Pingüino 50%", codigo="Ñ-7%")
        self.op.first_name, self.op.last_name = "Íñigo", "Güiza 5%"
        self.op.save()
        self.op2.first_name, self.op2.last_name = "Ángela", "Peña 6%"
        self.op2.save()
        self.sol, d = self.despachada()
        r, _ = self.recibir(self.escanear(d).json())
        self.assertEqual(r.status_code, 201, r.content)
        self.rem = Remision.objects.get(pk=d["id"])
        Remision.objects.filter(pk=self.rem.pk).update(conductor="José Muñoz 7%")
        self.otro = proyecto("Bodega 1000", cliente="Taller 500", codigo="B-70")

    def pedir(self, ruta, u=None, **filtros):
        r = self.como(u or self.lider).get(ruta, filtros)
        self.assertEqual(r.status_code, 200, r.content)
        return r

    def revisar(self, buscar, esperado, si, no=("zzz", "_")):
        for q in si:
            with self.subTest(q):
                self.assertEqual(buscar(q), esperado)
        for q in no:
            with self.subTest(q, no=True):
                self.assertEqual(buscar(q), [])

    def test_el_servidor_la_base_y_el_celular_siguen_la_misma_regla(self):
        for texto, esperado in json.loads(CASOS.read_text(encoding="utf-8"))["normalizar"]:
            with self.subTest(texto):
                self.assertEqual(normalizar(texto), esperado)
                en_la_base = Cliente.objects.values_list(SinTildes(Value(texto)), flat=True).first()
                self.assertEqual(en_la_base.strip(), esperado)

    def test_varias_palabras_con_la_misma_regla_del_celular(self):
        for texto, q, esperado in json.loads(CASOS.read_text(encoding="utf-8"))["coincide"]:
            with self.subTest(texto, q=q):
                Cliente.objects.filter(pk=self.otro.cliente_id).update(nombre=texto)
                hay = Cliente.objects.filter(en_alguno(q, "nombre"), pk=self.otro.cliente_id).exists()
                self.assertEqual(hay, esperado)

    def test_proyectos_y_clientes(self):
        def proyectos(q):
            return [x["nombre"] for x in self.pedir("/api/proyectos/", q=q).json()]

        def clientes(q):
            return [x["nombre"] for x in self.pedir("/api/clientes/", q=q).json()]

        self.revisar(
            proyectos,
            [self.p.nombre],
            ["estacion", "Estación", "ESTACIÓN", "ESTACION", "penon", "PEÑÓN", "100%", "ñ-7", "N-7%", "compania"],
        )
        self.revisar(proyectos, [self.p.nombre], ["penon estacion", "pinguino estacion n-7"], no=["estacion taller"])
        self.revisar(clientes, [self.p.cliente.nombre], ["50% pinguino"], no=["pinguino taller"])
        self.revisar(clientes, [self.p.cliente.nombre], ["compania", "COMPAÑÍA", "pinguino", "PINGÜINO", "50%"])
        # Al revés: con tilde también encuentra lo que se guardó sin tilde
        Proyecto.objects.filter(pk=self.otro.pk).update(nombre="ESTACION SUR")
        self.revisar(proyectos, ["ESTACION SUR"], ["estación sur"])

    def test_catalogo(self):
        def buscar(q):
            return [x["codigo"] for x in self.pedir("/api/materiales/", search=q).json()["results"]]

        Material.objects.filter(pk=self.cable.pk).update(nombre="CAÑERÍA DE UNIÓN 100%")
        Material.objects.filter(pk=self.tubo.pk).update(nombre="TUBO 1000")
        self.revisar(buscar, [self.cable.codigo], ["caneria", "cañería", "UNION caneria", "100%", "unión"])

    def test_solicitudes(self):
        def buscar(q):
            return [x["id"] for x in self.pedir("/api/solicitudes/", q=q).json()["results"]]

        si = ["estacion", "ESTACIÓN", "penon", "100%", "compania", "50%", "inigo", "ÍÑIGO", "guiza", "5%"]
        self.revisar(buscar, [self.sol["id"]], si)
        # AUD-136: el nombre y el apellido están en campos distintos; el proyecto y el cliente, también
        varias = ["Íñigo Güiza", "guiza inigo", "penon estacion", "inigo pinguino estacion"]
        self.revisar(buscar, [self.sol["id"]], varias, no=["inigo angela", "estacion bodega"])
        # En un borrador el cliente sale del proyecto
        Solicitud.objects.filter(pk=self.sol["id"]).update(cliente=None)
        self.revisar(buscar, [self.sol["id"]], ["pinguino"])

        def numero(n):
            return [x["id"] for x in self.pedir("/api/solicitudes/", numero=n).json()["results"]]

        self.revisar(numero, [self.sol["id"]], [self.sol["numero"], self.sol["numero"].lower()], no=("%", "_"))

    def test_remisiones(self):
        def buscar(q):
            return [x["id"] for x in self.pedir("/api/despachos/", q=q).json()["results"]]

        si = ["estacion", "PEÑÓN", "100%", "compania", "jose", "MUÑOZ", "munoz", "7%", "angela", "PENA", "6%"]
        self.revisar(buscar, [str(self.rem.pk)], [*si, self.sol["numero"].lower()])
        numero = str(self.rem.numero)  # el número exacto, también junto a otra palabra
        varias = ["Ángela Peña", "pena angela", "jose penon", numero, f"{numero} estacion", f"munoz {numero}"]
        self.revisar(buscar, [str(self.rem.pk)], varias, no=["angela inigo", f"{numero} bodega"])

    def test_sugerencias_de_conductor(self):
        def buscar(q):
            return self.pedir("/api/despachos/conductores/", self.alm, q=q).json()

        self.revisar(buscar, ["José Muñoz 7%"], ["jose", "JOSÉ", "munoz", "muñoz", "7%"])

    def test_consolidado_por_conductor(self):
        def buscar(q):
            wb = load_workbook(BytesIO(self.pedir("/api/reportes/consolidado/", self.alm, conductor=q).content))
            return [f[0] for h in ("Solicitudes", "Remisiones") for f in wb[h].iter_rows(min_row=2, values_only=True)]

        self.revisar(buscar, [self.sol["numero"], self.rem.numero_texto], ["jose", "MUÑOZ", "munoz", "7%"])

    def test_bitacora(self):
        r = registrar(
            Registro.Accion.ANULAR,
            usuario_texto="Bitácora Nuñez 1%",
            objeto_texto="Remisión Ñandú 2%",
            detalle="Se dañó en la vía 3%",
        )

        def buscar(q):
            return [x["id"] for x in self.pedir("/api/bitacora/", q=q).json()["results"]]

        si = ["bitacora nunez", "NUÑEZ", "1%", "nandu", "ÑANDÚ", "2%", "se dano", "dañó", "VIA 3%"]
        self.revisar(buscar, [r.pk], si)
        self.revisar(buscar, [r.pk], ["nunez nandu", "via remision bitacora"], no=["nandu zzz"])

    def test_los_duplicados_siguen_con_su_regla(self):
        """Aquí solo cambia la búsqueda: «Estacion» y «Estación» se pueden crear, como antes."""
        r = self.como(self.lider).post(
            "/api/clientes/", {"nombre": self.p.cliente.nombre.replace("ñ", "n")}, format="json"
        )
        self.assertEqual(r.status_code, 201, r.content)
