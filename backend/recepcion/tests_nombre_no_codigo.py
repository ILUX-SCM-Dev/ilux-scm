"""AUD-112: a la persona se le habla del elemento por su nombre. El código solo sale si hay dos con el mismo nombre."""

import tempfile
from io import BytesIO

from django.test import SimpleTestCase, override_settings
from openpyxl import load_workbook
from rest_framework.test import APITestCase

from auditoria.models import Registro
from catalogo.models import Material
from catalogo.nombres import nombrar
from remisiones import documentos
from remisiones.models import Remision
from remisiones.tests_documentos import textos_del_pdf

from .models import Recepcion
from .tests import Base

LARGO = "CABLE TRENZADO DE EJEMPLO PARA PRUEBAS 4 X 6 NEGRO"
MEDIA = tempfile.mkdtemp()


class NombrarTests(SimpleTestCase):
    def test_el_codigo_solo_distingue_los_repetidos(self):
        filas = [(1, "100", "Cable"), (2, "200", "TUBO  EMT"), (3, "201", "tubo emt")]
        self.assertEqual(nombrar(filas), {1: "Cable", 2: "TUBO  EMT (código 200)", 3: "tubo emt (código 201)"})


@override_settings(MEDIA_ROOT=MEDIA)
class NombreEnVezDeCodigoTests(Base, APITestCase):
    def setUp(self):
        super().setUp()
        Material.objects.filter(pk=self.cable.pk).update(codigo="10567", nombre=LARGO)
        _, self.d = self.despachada()
        self.q = self.escanear(self.d).json()
        self.id_cable, self.id_tubo = (e["id"] for e in self.q["elementos"])

    def con(self, **cable):
        return self.recibir(
            self.q,
            [
                {"elemento": self.id_cable, "resultado": "NOVEDAD", **cable},
                {"elemento": self.id_tubo, "resultado": "RECIBIDO"},
            ],
        )[0]

    def test_los_mensajes_al_recibir_dicen_el_nombre(self):
        self.assertEqual(self.con(recibido="1").json()["detail"], f"{LARGO}: escribe qué pasó.")
        self.assertEqual(
            self.con(novedad="Faltó").json()["detail"],
            f"{LARGO}: escribe cuánto llegó. Si no llegó nada, escribe 0.",
        )
        r, _ = self.recibir(self.q, [{"elemento": self.id_tubo, "resultado": "RECIBIDO"}])
        self.assertEqual(r.json()["detail"], f"Falta decir cómo llegó: {LARGO}.")

    def test_documentos_nuevos_con_el_nombre_y_bitacora_con_el_codigo(self):
        self.assertEqual(self.con(novedad="Llegó cortado", recibido="4").status_code, 201)
        c = self.como(self.alm)
        texto = " ".join(textos_del_pdf(documentos, Remision.objects.get(pk=self.d["id"])))
        self.assertIn(f"Novedad en {LARGO}: Llegó cortado", texto)
        self.assertIn(f"10567 · {LARGO}", texto)  # en la tabla, el código sigue
        libro = load_workbook(BytesIO(c.get(f"/api/despachos/{self.d['id']}/excel/").content))
        datos = {f[0]: f[1] for f in libro["Remision"].iter_rows(values_only=True)}
        self.assertEqual(datos[f"Novedad en {LARGO}"], "Llegó cortado")
        reg = Registro.objects.filter(accion="RECIBIR").get()
        self.assertEqual(reg.cambios["novedades"], ["10567: llegó 4.00 · Llegó cortado"])
        self.assertTrue(Recepcion.objects.get().pdf_sha256)

    def test_preparar_el_despacho_dice_el_nombre(self):
        s = self.autorizada()
        d = self.abrir(s)
        c = self.como(self.alm)
        casos = (
            ([{"material": self.tubo.id, "cantidad": "1.5"}], "Tubo: escribe un número entero, sin decimales."),
            (
                [{"material": self.viejo.id, "cantidad": "1"}],
                "Viejo está archivado en el catálogo: quítalo de la lista.",
            ),
            ([{"material": self.cable.id, "cantidad": "1"}] * 2, f"{LARGO} está repetido: deja una sola fila."),
        )
        for elementos, texto in casos:
            r = c.patch(f"/api/despachos/{d['id']}/", {"version": d["version"], "elementos": elementos}, format="json")
            self.assertEqual((r.status_code, r.json()["detail"]), (400, texto))

    def test_un_codigo_que_no_es_de_una_remision_dice_que_hoja_buscar(self):
        """AUD-115: buscaron el QR en la hoja de la solicitud, que no lo tiene."""
        rutas = ((self.op2, "/api/recepciones/remision/inventado:xx/"), (self.alm, "/api/despachos/qr/inventado:xx/"))
        for u, ruta in rutas:
            r = self.como(u).get(ruta)
            self.assertEqual(r.status_code, 404)
            self.assertIn("Busca la hoja que dice «Remisión de materiales»", r.json()["detail"])
