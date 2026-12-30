"""AUD-130: los documentos salen completos y legibles con los textos más largos que se permiten. Datos sintéticos."""

from unittest.mock import patch

from reportlab.platypus import Paragraph
from rest_framework.test import APITestCase

from catalogo.models import Material
from recepcion import documentos as soporte
from recepcion.models import Recepcion
from recepcion.tests import Base
from solicitudes import documentos as doc_solicitud
from solicitudes.models import Solicitud

from . import documentos
from .models import Remision

LARGO = "MATERIAL GOLPEADO EN LA ESQUINA "


def largo(n):
    return (LARGO * (n // len(LARGO) + 1))[:n].strip().ljust(n, "X")


def _texto(p):
    """Lo que se dibuja de un párrafo. Si pasa de una hoja a otra, cada parte trae solo sus renglones."""
    palabras = p.getPlainText().split()
    if not palabras:
        for r in p.blPara.lines:
            palabras += r[1] if isinstance(r, tuple) else [w.text for w in r.words]
    return " ".join(palabras)


def renglones(generar):
    """[(hoja, texto)] de cada párrafo del PDF que arma `generar`, en el orden en que se dibuja."""
    vistos, dibujar = [], Paragraph.draw

    def draw(p):
        vistos.append((p.canv.getPageNumber(), _texto(p)))
        dibujar(p)

    with patch.object(Paragraph, "draw", draw):
        pdf = generar()
    assert pdf.startswith(b"%PDF")
    return vistos


def hoja_de(vistos, texto):
    hojas = [h for h, t in vistos if texto in t]
    assert hojas, f"No sale «{texto}»"
    return hojas[0]


class DocumentosLargosTests(Base, APITestCase):
    def materiales(self, n):
        return [
            Material.objects.create(
                codigo=f"L-{i:03d}", nombre=f"Material {i:03d}", grupo=self.cable.grupo, unidad="UND"
            )
            for i in range(n)
        ]

    def recibida(self, n, novedad="", observacion=""):
        """Una remisión con `n` elementos, despachada y recibida, todos con la misma novedad y observación."""
        elementos = [{"material": m.id, "cantidad": "5", "observacion": observacion} for m in self.materiales(n)]
        _, d = self.despachada(elementos)
        q = self.escanear(d).json()
        con = {"resultado": "NOVEDAD", "recibido": "1", "novedad": novedad} if novedad else {"resultado": "RECIBIDO"}
        r, _ = self.recibir(q, [{"elemento": e["id"], **con} for e in q["elementos"]])
        self.assertEqual(r.status_code, 201, r.content[:300])
        return Remision.objects.get(pk=d["id"])

    def test_60_novedades_de_mil_letras_y_60_observaciones(self):
        rem = self.recibida(60, largo(1000), largo(255))
        for oficial in (False, True):
            with self.subTest(oficial=oficial):
                vistos = renglones(lambda o=oficial: documentos.generar_pdf(rem, oficial=o))
                # Los títulos y sus nombres, en la misma hoja
                hoja = hoja_de(vistos, "Entregado por")
                self.assertEqual(hoja, hoja_de(vistos, "Conductor"))
                i = next(i for i, (_, t) in enumerate(vistos) if t == "Entregado por")
                self.assertEqual({h for h, _ in vistos[i : i + 4]}, {hoja})
                j = next(i for i, (_, t) in enumerate(vistos) if t == "Observaciones")
                self.assertEqual(vistos[j][0], vistos[j + 1][0])
                for n in (0, 59):  # cada una sale completa, con su material
                    self.assertTrue(any(t.startswith(f"Material {n:03d}: ") for _, t in vistos))
                    self.assertEqual(any(f"Novedad en Material {n:03d}" in t for _, t in vistos), not oficial)
                letras = sum(t.count("GOLPEADO") for _, t in vistos)
                una = largo(1000).count("GOLPEADO") * (not oficial) + 2 * largo(255).count("GOLPEADO")
                self.assertEqual(letras, 60 * una)  # en la tabla y en Observaciones, sin perder nada entre hojas
        r = self.como(self.alm).get(f"/api/despachos/{rem.pk}/pdf/")
        self.assertEqual(r.status_code, 200)

    def test_una_por_renglon_y_con_pocas_cabe_en_una_hoja(self):
        rem = self.recibida(3, "Llegó roto", "Rollo azul")
        vistos = renglones(lambda: documentos.generar_pdf(rem))
        self.assertEqual({h for h, _ in vistos}, {1})
        textos = [t for _, t in vistos]
        self.assertIn("Material 000: Rollo azul", textos)
        self.assertIn("Novedad en Material 000: Llegó roto", textos)

    def test_el_soporte_sale_con_la_novedad_mas_larga(self):
        rem = self.recibida(2, "W" * 2000)
        vistos = renglones(lambda: soporte.generar(Recepcion.objects.get(remision=rem)))
        self.assertGreater(hoja_de(vistos, "Recibido por"), 1)

    def test_el_motivo_mas_largo_no_tumba_la_remision(self):
        rem = self.recibida(1)
        for estado, campo in (
            (Remision.Estado.ANULADA, "motivo_anulacion"),
            ("PENDIENTE_ENTREGA", "motivo_no_entrega"),
        ):
            rem.estado = estado
            for texto in (largo(2000), "W" * 9000):  # el segundo: algo guardado antes de que hubiera límite
                setattr(rem, campo, texto)
                with self.subTest(estado=estado, letras=len(texto)):
                    renglones(lambda: documentos.generar_pdf(rem))

    def test_el_motivo_mas_largo_no_tumba_la_solicitud(self):
        sol = Solicitud.objects.get(pk=self.autorizada()["id"])
        sol.estado = Solicitud.Estado.CANCELADA
        for texto in (largo(2000), "W" * 9000):
            sol.motivo_cancelacion = texto
            with self.subTest(letras=len(texto)):
                vistos = renglones(lambda: doc_solicitud.generar_pdf(sol, True))
                hoja_de(vistos, "Elementos solicitados")
