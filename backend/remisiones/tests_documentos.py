"""#45: PDF (formato OP-I-F-01) y Excel de la remisión, desde la foto de cada versión. Datos sintéticos."""

import hashlib
from io import BytesIO
from unittest.mock import patch

from openpyxl import load_workbook
from reportlab.pdfgen.canvas import Canvas
from rest_framework.test import APIClient, APITestCase

from catalogo.models import Material
from cuentas.permisos import OPERATIVO
from cuentas.pruebas import usuario

from . import documentos
from .documentos import remision_de_token, token_qr, vista
from .models import Remision, VersionRemision
from .tests_auditoria4 import Ayudas


def textos_del_pdf(modulo, *args):
    """Los párrafos que lleva el PDF, sin tener que leer el archivo."""
    with patch.object(modulo, "Paragraph", wraps=modulo.Paragraph) as p:
        modulo.generar_pdf(*args)
    return [c.args[0] for c in p.call_args_list]


class DocumentosTests(Ayudas, APITestCase):
    def generada(self):
        s = self.autorizada()
        return s, self.remision(s, [{"material": self.cable.id, "cantidad": "5.25", "observacion": "rollo azul"}])

    def test_pdf_oficial_se_guarda_al_generar_y_no_cambia(self):
        _, g = self.generada()
        v = VersionRemision.objects.get(remision_id=g["id"])
        self.assertTrue(bytes(v.pdf_oficial).startswith(b"%PDF"))
        self.assertEqual(v.pdf_sha256, hashlib.sha256(bytes(v.pdf_oficial)).hexdigest())
        r = self.como(self.alm).get(f"/api/despachos/{g['id']}/pdf/?version=1")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(hashlib.sha256(r.content).hexdigest(), v.pdf_sha256)  # el guardado, no uno nuevo
        self.assertIn(f"Remision_{g['numero_texto']}_v1.pdf", r["Content-Disposition"])
        # Renombrar el material o despachar no cambia el oficial
        self.cable.nombre = "Otro nombre"
        self.cable.save()
        self.como(self.alm).post(
            f"/api/despachos/{g['id']}/despachar/", {"version": g["version"], "conductor": "Ana"}, format="json"
        )
        r2 = self.como(self.alm).get(f"/api/despachos/{g['id']}/pdf/?version=1")
        self.assertEqual(r2.content, r.content)

    def test_corregir_el_elemento_en_gestion_no_cambia_el_pdf_ya_generado(self):
        # AUD-137: nombre, grupo, unidad y tipo, por donde los cambia la pantalla
        _, g = self.generada()
        ruta = f"/api/despachos/{g['id']}/pdf/?version=1"
        antes = self.como(self.alm).get(ruta).content
        cambios = {"nombre": "Otro", "grupo_nombre": "OTRO GRUPO", "unidad": "UND", "tipo": "EQUIPO"}
        r = self.como(self.lider).patch(f"/api/materiales/{self.cable.pk}/", cambios, format="json")
        self.assertEqual((r.status_code, r.json()["nombre"]), (200, "OTRO"), r.content)
        self.assertEqual(self.como(self.alm).get(ruta).content, antes)

    def test_cada_version_nueva_tiene_su_oficial_y_la_anterior_se_conserva(self):
        _, g = self.generada()
        h1 = VersionRemision.objects.get(remision_id=g["id"], numero=1).pdf_sha256
        m = (
            self.como(self.alm)
            .post(
                f"/api/despachos/{g['id']}/modificar/",
                {
                    "version": g["version"],
                    "motivo": "Llegó menos",
                    "elementos": [{"material": self.cable.id, "cantidad": "3"}],
                },
                format="json",
            )
            .json()
        )
        self.assertEqual([v["pdf_oficial"] for v in m["versiones"]], [True, True])
        v1, v2 = VersionRemision.objects.filter(remision_id=g["id"]).order_by("numero")
        self.assertEqual(v1.pdf_sha256, h1)
        self.assertNotEqual(v2.pdf_sha256, h1)
        d = vista(Remision.objects.get(pk=g["id"]))
        self.assertEqual((d["version"], d["motivo"], d["elementos"][0]["cantidad"]), (2, "Llegó menos", "3.00"))

    def test_datos_del_formato_desde_la_foto(self):
        _, g = self.generada()
        self.cable.nombre = "Renombrado"
        self.cable.save()
        d = vista(Remision.objects.get(pk=g["id"]))
        e = d["elementos"][0]
        # Cant (pedido) · Und · Material · E · P, sin precios
        self.assertEqual(
            (e["pedido"], e["unidad"], e["nombre"], e["cantidad"], e["pendiente"]),
            ("12.50", "MT", "Cable", "5.25", "7.25"),
        )
        self.assertEqual(d["proyecto"]["nombre"], "Obra")
        self.assertEqual(d["origen"], "generada")

    def test_el_pdf_nuevo_habla_de_tu(self):
        """AUD-143: decía «Escanee con su sesión iniciada», y toda la app habla de «tú»."""
        with patch.object(documentos, "Paragraph", wraps=documentos.Paragraph) as escrito:
            self.generada()
        textos = [c.args[0] for c in escrito.call_args_list]
        self.assertIn("Escanea con tu sesión iniciada en el SCM", textos)

    def test_pdf_de_consulta_y_excel(self):
        _, g = self.generada()
        c = self.como(self.alm)
        r = c.get(f"/api/despachos/{g['id']}/pdf/")
        self.assertEqual((r.status_code, r["Content-Type"]), (200, "application/pdf"))
        self.assertTrue(r.content.startswith(b"%PDF"))
        x = c.get(f"/api/despachos/{g['id']}/excel/")
        self.assertEqual(x.status_code, 200)
        wb = load_workbook(BytesIO(x.content))
        filas = list(wb["Elementos"].iter_rows(values_only=True))
        self.assertEqual(filas[0], ("Cant", "Und", "Código", "Material", "E", "R", "P", "D", "Observación"))
        self.assertEqual(filas[1][:5], (12.5, "MT", "100", "Cable", 5.25))
        self.assertEqual(filas[1][8], "rollo azul")
        datos = dict(wb["Remision"].iter_rows(min_row=2, values_only=True))
        self.assertEqual(datos["Remisión"], g["numero_texto"])
        self.assertNotIn("Valor", " ".join(str(k) for k in datos))  # sin valores comerciales

    def test_una_anulada_o_vieja_sigue_teniendo_documento(self):
        _, g = self.generada()
        self.como(self.alm).post(
            f"/api/despachos/{g['id']}/anular/", {"version": g["version"], "motivo": "x"}, format="json"
        )
        self.assertEqual(self.como(self.alm).get(f"/api/despachos/{g['id']}/pdf/").status_code, 200)
        # AUD-76: decía «Pendiente de recepción… al escanear el QR», y una anulada no se puede recibir
        textos = " ".join(textos_del_pdf(documentos, Remision.objects.get(pk=g["id"])))
        self.assertIn("Está anulada: no se recibe.", textos)
        self.assertNotIn("Pendiente de recepción", textos)
        # Versión de antes del #45, sin PDF guardado: se arma y se guarda la primera vez
        VersionRemision.objects.filter(remision_id=g["id"]).update(pdf_oficial=None, pdf_sha256="")
        r = self.como(self.alm).get(f"/api/despachos/{g['id']}/pdf/?version=1")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(VersionRemision.objects.get(remision_id=g["id"]).pdf_sha256)

    def test_cada_hoja_dice_de_que_documento_es(self):
        # AUD-75: desde la segunda solo decía «Página 2», y sueltas no se sabía de cuál remisión eran
        otros = [Material.objects.create(codigo=f"H-{i}", nombre=f"M {i}", grupo=self.cable.grupo) for i in range(45)]
        filas = [{"material": m.id, "cantidad": "2"} for m in otros]
        s = self.autorizada()
        g = self.remision(s, filas)
        for ruta, texto, hojas in (
            (f"/api/despachos/{g['id']}/pdf/", f"Remisión {g['numero_texto']} v1", 2),
            (f"/api/solicitudes/{s['id']}/pdf/", f"Solicitud {s['numero']}", 1),
        ):
            with patch.object(Canvas, "drawRightString", autospec=True) as dibujado:
                self.assertEqual(self.como(self.lider).get(ruta).status_code, 200)
            pies = [c.args[3] for c in dibujado.call_args_list if "Página" in c.args[3]]
            self.assertGreaterEqual(len(pies), hojas)
            self.assertEqual(pies, [f"{texto} · Página {n}" for n in range(1, len(pies) + 1)])

    def test_permisos_y_preparacion(self):
        s, g = self.generada()
        # Quien hizo la solicitud ve su PDF; otro operativo, no (AUD-106)
        self.assertEqual(self.como(self.op).get(f"/api/despachos/{g['id']}/pdf/").status_code, 200)
        otro = usuario("op9", OPERATIVO)
        self.assertEqual(self.como(otro).get(f"/api/despachos/{g['id']}/pdf/").status_code, 404)
        p = self.abrir(s)
        self.assertEqual(self.como(self.alm).get(f"/api/despachos/{p['id']}/pdf/").status_code, 404)
        self.assertEqual(self.como(self.alm).get(f"/api/despachos/{g['id']}/pdf/?version=9").status_code, 404)

    def test_qr_firmado_solo_con_sesion(self):
        _, g = self.generada()
        rem = Remision.objects.get(pk=g["id"])
        t = token_qr(rem)
        self.assertNotIn(g["numero_texto"], t)
        self.assertEqual(remision_de_token(t), str(rem.pk))
        self.assertIsNone(remision_de_token(t[:-2] + "xx"))
        sin_sesion = APIClient().get(f"/api/despachos/qr/{t}/")
        self.assertIn(sin_sesion.status_code, (401, 403))
        self.assertNotIn(g["numero_texto"], sin_sesion.content.decode())
        r = self.como(self.alm).get(f"/api/despachos/qr/{t}/")
        self.assertEqual(r.json()["numero_texto"], g["numero_texto"])
        self.assertEqual(self.como(self.alm).get("/api/despachos/qr/inventado/").status_code, 404)


class HistorialTests(Ayudas, APITestCase):
    """#46: el historial de remisiones es el de las nuevas, con búsqueda y filtros."""

    def test_busca_por_numero_solicitud_o_proyecto_y_excluye_preparaciones(self):
        s = self.autorizada()
        g = self.remision(s, [{"material": self.cable.id, "cantidad": "1"}])
        self.abrir(s)  # una preparación abierta
        c = self.como(self.alm)

        def lista(q):
            r = c.get("/api/despachos/?generadas=1" + q).json()
            return [x["id"] for x in r.get("results", r)]

        self.assertEqual(lista(""), [g["id"]])
        self.assertEqual(lista(f"&q={g['numero']}"), [g["id"]])
        self.assertEqual(lista(f"&q={s['numero'][-4:]}"), [g["id"]])
        self.assertEqual(lista("&q=Obra"), [g["id"]])
        self.assertEqual(lista("&q=nada"), [])
        self.assertEqual(lista(f"&proyecto={self.p.id}"), [g["id"]])
        self.assertEqual(lista("&desde=2099-01-01"), [])
        fila = (lambda x: x.get("results", x))(c.get("/api/despachos/?generadas=1").json())[0]
        self.assertEqual(fila["proyecto_nombre"], "Obra")
