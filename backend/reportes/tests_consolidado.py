"""#53: Excel consolidado con filtros (§11.2). Datos sintéticos."""

import uuid
from decimal import Decimal
from io import BytesIO
from unittest import mock

from django.contrib.auth import get_user_model
from django.db import connection
from django.test.utils import CaptureQueriesContext
from openpyxl import load_workbook
from rest_framework.test import APIClient, APITestCase

from auditoria.models import Registro
from catalogo.models import Material
from cuentas.permisos import OPERATIVO
from cuentas.pruebas import usuario
from proyectos.pruebas import proyecto
from recepcion.tests import Base
from remisiones.models import Remision, VersionRemision
from solicitudes.models import Autorizacion, Solicitud

from . import consolidado

HOJAS = ["Filtros", "Solicitudes", "Elementos de solicitudes", "Remisiones", "Elementos de remisiones"]


class ConsolidadoTests(Base, APITestCase):
    def setUp(self):
        super().setUp()
        # Una solicitud despachada y recibida con novedad, en "Obra"
        self.s1, d = self.despachada()
        q = self.escanear(d).json()
        cable, tubo = q["elementos"]
        res, _ = self.recibir(
            q,
            resultados=[
                {"elemento": cable["id"], "resultado": "NOVEDAD", "recibido": "5", "novedad": "Faltó un pedazo"},
                {"elemento": tubo["id"], "resultado": "RECIBIDO"},
            ],
        )
        assert res.status_code == 201, res.content
        self.rem = Remision.objects.get(pk=d["id"])
        # Otra solicitud autorizada, sin remisión, en "Obra 2" y con número de servicio
        self.p2 = proyecto("Obra 2", cliente="Otro cliente")
        with mock.patch.object(self, "p", self.p2):  # se pide y se firma en "Obra 2": la foto lo dice
            self.s2 = self.autorizada()
        Solicitud.objects.filter(pk=self.s2["id"]).update(numero_servicio=777)

    def bajar(self, u=None, **filtros):
        return self.como(u or self.alm).get("/api/reportes/consolidado/", filtros)

    def leer(self, r):
        self.assertEqual(r.status_code, 200, r.content[:300])
        wb = load_workbook(BytesIO(r.content))
        hojas = {h: list(wb[h].iter_rows(min_row=2, values_only=True)) for h in wb.sheetnames}
        return wb, hojas

    def numeros(self, hojas):
        return [f[0] for f in hojas["Solicitudes"]], [f[0] for f in hojas["Remisiones"]]

    def test_hojas_y_contenido_sin_precios(self):
        r = self.bajar()
        self.assertIn("SCM_consolidado_", r["Content-Disposition"])
        wb, h = self.leer(r)
        self.assertEqual(wb.sheetnames, HOJAS)
        self.assertEqual(sorted(self.numeros(h)[0]), sorted([self.s1["numero"], self.s2["numero"]]))
        rem = h["Remisiones"][0]
        self.assertEqual(rem[0], self.rem.numero_texto)
        self.assertEqual((rem[11], rem[13], rem[15], rem[16]), ("Luis", "Ana Ruiz", 1, "Sí"))
        el = [f for f in h["Elementos de remisiones"] if f[2] == "100"][0]
        self.assertEqual((el[3], el[5], el[6], el[8]), ("Cable", Decimal("5.25"), Decimal("5"), "Faltó un pedazo"))
        s2 = [f for f in h["Solicitudes"] if f[0] == self.s2["numero"]][0]
        self.assertEqual((s2[2], s2[4], s2[5]), (777, "Obra 2", "Otro cliente"))
        encabezados = [c.value for ws in wb if ws.title != "Filtros" for c in ws[1]]  # Filtros es Dato · Valor
        self.assertFalse([e for e in encabezados if e and ("precio" in e.lower() or "valor" in e.lower())])

    def test_cada_filtro_deja_solo_lo_suyo(self):
        s1, s2, rem = self.s1["numero"], self.s2["numero"], self.rem.numero_texto
        casos = [
            ({"proyecto": self.p2.pk}, [s2], []),
            ({"cliente": self.p2.cliente_id}, [s2], []),
            ({"servicio": 777}, [s2], []),
            ({"conductor": "lui"}, [s1], [rem]),
            ({"receptor": self.op2.pk}, [s1], [rem]),
            ({"solicitante": self.op2.pk}, [], []),
            ({"estado": "AUTORIZADA"}, [s2], [rem]),  # un estado de solicitud no filtra las remisiones
            ({"estado": "ANULADA"}, [s1, s2], []),
            ({"estado": "AUTORIZADA,RECIBIDA_NOVEDADES"}, [s2], [rem]),
            ({"desde": "2099-01-01"}, [], []),
        ]
        for filtros, sols, rems in casos:
            with self.subTest(filtros):
                _, h = self.leer(self.bajar(**filtros))
                got_sols, got_rems = self.numeros(h)
                self.assertEqual((sorted(got_sols), got_rems), (sorted(sols), rems))

    def test_conductor_y_receptor_se_cumplen_en_la_misma_remision(self):
        """AUD-55: S tiene la remisión A (Carlos la llevó, la recibió Pedro) y la B (Andrés, Juan)."""
        pedro, juan = (usuario(n, OPERATIVO, first_name=n.title()) for n in ("pedro", "juan"))
        s = self.autorizada()
        numeros = {}
        for conductor, receptor in (("Carlos", pedro), ("Andrés", juan)):
            g = self.remision(
                s, [{"material": self.cable.id, "cantidad": "1"}, {"material": self.tubo.id, "cantidad": "1"}]
            )
            d = self.como(self.alm).post(
                f"/api/despachos/{g['id']}/despachar/", {"version": g["version"], "conductor": conductor}, format="json"
            )
            r, _ = self.recibir(self.escanear(d.json(), receptor).json(), u=receptor)
            self.assertEqual(r.status_code, 201, r.content)
            numeros[conductor] = g["numero_texto"]
        a, b, ambos = numeros["Carlos"], numeros["Andrés"], f"{self.cable.pk},{self.tubo.pk}"
        casos = [
            ({"conductor": "Carlos", "receptor": juan.pk}, [], []),
            ({"conductor": "Andrés", "receptor": pedro.pk}, [], []),
            ({"conductor": "Carlos", "receptor": pedro.pk}, [s["numero"]], [a]),
            ({"conductor": "Andrés", "receptor": juan.pk}, [s["numero"]], [b]),
            # Las dos remisiones y los dos materiales cumplen: la solicitud sale una sola vez
            ({"conductor": "a", "solicitante": self.op.pk, "materiales": ambos}, [s["numero"]], [a, b]),
            # El material es el que se pidió; el conductor, de alguna remisión de esa solicitud
            ({"conductor": "Carlos", "materiales": str(self.extra.pk)}, [], []),
        ]
        for filtros, sols, rems in casos:
            with self.subTest(filtros):
                _, h = self.leer(self.bajar(**filtros))
                self.assertEqual(self.numeros(h), (sols, rems))

    def test_filtro_de_materiales_tambien_en_las_hojas_de_elementos(self):
        _, h = self.leer(self.bajar(materiales=str(self.tubo.pk)))
        self.assertEqual({f[1] for f in h["Elementos de solicitudes"]}, {"200"})
        self.assertEqual({f[2] for f in h["Elementos de remisiones"]}, {"200"})
        _, h = self.leer(self.bajar(materiales=str(self.extra.pk)))
        self.assertEqual(self.numeros(h), ([], []))

    def test_nombres_de_la_foto_y_lo_recibido_solo_para_la_version_firmada(self):
        Material.objects.filter(pk=self.cable.pk).update(nombre="Cable renombrado")
        _, h = self.leer(self.bajar())
        self.assertIn("Cable", [f[3] for f in h["Elementos de remisiones"]])  # RN9: la foto, no el catálogo
        g = self.como(self.alm).get(f"/api/despachos/{self.rem.pk}/").json()
        r = self.como(self.alm).post(
            f"/api/despachos/{self.rem.pk}/modificar/",
            {
                "version": g["version"],
                "motivo": "Corrección",
                "elementos": [{"material": self.cable.id, "cantidad": "3"}],
            },
            format="json",
        )
        self.assertEqual(r.status_code, 200, r.content)
        _, h = self.leer(self.bajar())
        self.assertEqual((h["Remisiones"][0][1], h["Remisiones"][0][15]), (2, 1))
        self.assertEqual([(f[1], f[6]) for f in h["Elementos de remisiones"]], [(2, None)])  # RN8

    def test_lo_firmado_y_lo_emitido_no_cambian_con_el_catalogo(self):
        """AUD-59: después de firmar y emitir cambian el material, su unidad, el proyecto, el cliente y el nombre de
        quien pidió. El consolidado dice lo mismo que los documentos, no lo de hoy."""
        s1 = Solicitud.objects.select_related("proyecto__cliente", "cliente").get(pk=self.s1["id"])
        cliente = s1.cliente or s1.proyecto.cliente
        antes = (s1.proyecto.nombre, cliente.nombre, self.op.get_full_name() or self.op.username)
        _, h0 = self.leer(self.bajar())
        Material.objects.filter(pk=self.cable.pk).update(nombre="Cable renombrado", unidad="UND")
        s1.proyecto.nombre = "Obra renombrada"
        s1.proyecto.save()
        cliente.nombre = "Cliente renombrado"
        cliente.save()
        get_user_model().objects.filter(pk=self.op.pk).update(first_name="Otro", last_name="Nombre")
        _, h = self.leer(self.bajar())
        for hoja in ("Elementos de solicitudes", "Elementos de remisiones"):
            self.assertEqual(h[hoja], h0[hoja], hoja)
        sol = next(f for f in h["Solicitudes"] if f[0] == s1.numero)
        self.assertEqual((sol[4], sol[5], sol[6], sol[11]), (*antes, "Como se firmó"))
        rem = h["Remisiones"][0]
        self.assertEqual((rem[6], rem[7], rem[8], rem[17]), (*antes, "Como se emitió"))
        # Lo mismo que dice el Excel individual de la solicitud
        wb = load_workbook(BytesIO(self.como(self.lider).get(f"/api/solicitudes/{s1.pk}/excel/").content))
        texto = str([f for ws in wb for f in ws.iter_rows(values_only=True)])
        self.assertIn(antes[0], texto)
        self.assertNotIn("renombrad", texto)

    def test_sin_foto_usa_lo_de_hoy_y_lo_dice(self):
        en_revision = self.como(self.op).post(
            "/api/solicitudes/",
            {
                "id": str(uuid.uuid4()),
                "proyecto": self.p.id,
                "fecha_requerida": "2030-01-10",
                "elementos": [{"material": self.cable.id, "cantidad": "1"}],
            },
            format="json",
        )
        s3 = self.como(self.op).post(
            f"/api/solicitudes/{en_revision.json()['id']}/enviar/", {"version": 1}, format="json"
        )
        self.assertEqual(s3.status_code, 200, s3.content)
        Autorizacion.objects.filter(solicitud_id=self.s1["id"]).update(contenido=None)
        self.rem.versiones.update(contenido=None)
        Material.objects.filter(pk=self.cable.pk).update(nombre="Cable de hoy")
        _, h = self.leer(self.bajar(self.lider))  # almacén no ve la que está sin firmar
        origen = {f[0]: f[11] for f in h["Solicitudes"]}
        self.assertEqual(origen[s3.json()["numero"]], "Datos de hoy: sin firma")
        self.assertEqual(origen[self.s1["numero"]], "Datos de hoy: se firmó antes de guardar lo firmado")
        self.assertEqual(origen[self.s2["numero"]], "Como se firmó")
        self.assertEqual(h["Remisiones"][0][17], "Datos de hoy: se emitió antes de guardar lo emitido")
        nombres = {(f[0], f[2]) for f in h["Elementos de solicitudes"] if f[1] == "100"}
        self.assertIn((self.s1["numero"], "Cable de hoy"), nombres)
        self.assertIn((self.s2["numero"], "Cable"), nombres)

    def test_las_consultas_no_crecen_con_las_remisiones_ni_traen_los_pdf(self):
        """AUD-56: el mismo número de consultas con una remisión que con tres, con foto y sin ella."""

        def consultas():
            with CaptureQueriesContext(connection) as c:
                self.assertEqual(self.bajar().status_code, 200)
            self.assertFalse([q["sql"][:200] for q in c if "pdf_oficial" in q["sql"] or '"png"' in q["sql"]])
            return len(c)

        con_una = consultas()
        VersionRemision.objects.update(contenido=None)
        una_sin_foto = consultas()
        for _ in range(2):
            _, d = self.despachada()
            self.assertEqual(self.recibir(self.escanear(d).json())[0].status_code, 201)
        self.assertEqual(consultas(), una_sin_foto)  # una sin foto y dos con foto
        VersionRemision.objects.update(contenido=None)
        self.assertEqual(consultas(), una_sin_foto)
        # Con foto, el número tampoco crece
        self.assertLessEqual(con_una, una_sin_foto)
        self.assertLess(una_sin_foto, 40)

    def test_permisos_borradores_y_bitacora(self):
        borrador = str(uuid.uuid4())
        self.como(self.op).post(
            "/api/solicitudes/",
            {"id": borrador, "proyecto": self.p.id, "elementos": [{"material": self.cable.id, "cantidad": "1"}]},
            format="json",
        )
        for u in (self.alm, self.lider, self.dir, self.admin):
            _, h = self.leer(self.bajar(u))
            self.assertEqual(len(h["Solicitudes"]), 2, u.username)  # el borrador no sale
        self.assertEqual(self.bajar(self.op).status_code, 403)
        self.assertEqual(self.como(self.op).get("/api/reportes/personas/").status_code, 403)
        self.assertIn(APIClient().get("/api/reportes/consolidado/").status_code, (401, 403))
        self.bajar(proyecto=self.p2.pk)
        reg = Registro.objects.filter(accion=Registro.Accion.GENERAR, detalle="Excel consolidado").latest("fecha")
        self.assertEqual((reg.usuario, reg.cambios["filtros"]), (self.alm, {"Proyecto": "Obra 2"}))

    def test_filtros_invalidos(self):
        for filtros, campo in (
            ({"estado": "INVENTADO"}, "estado"),
            ({"desde": "2030-02-01", "hasta": "2030-01-01"}, "hasta"),
            ({"materiales": "abc"}, "materiales"),
            ({"proyecto": "x"}, "proyecto"),
        ):
            with self.subTest(filtros):
                r = self.bajar(**filtros)
                self.assertEqual(r.status_code, 400)
                self.assertIn(campo, r.json()["errores"])

    def test_tope_de_filas_lo_dice_en_la_hoja_filtros(self):
        with mock.patch.object(consolidado, "TOPE", 1):
            _, h = self.leer(self.bajar())
        self.assertEqual(len(h["Solicitudes"]), 1)
        datos = dict(h["Filtros"])
        self.assertEqual(datos["Solicitudes"], 2)
        self.assertIn("primeras 1 de 2", datos["Aviso: solicitudes"])

    def test_tope_de_elementos_corta_entre_documentos_y_lo_dice(self):
        """AUD-57: con sitio para 3 filas, la segunda solicitud (2 elementos) no cabe completa: no sale a medias."""
        completo = self.bajar()
        self.assertNotIn("X-Excel-Acotado", completo)
        with mock.patch.object(consolidado, "TOPE_ELEMENTOS", 3):
            r = self.bajar()
        self.assertEqual(r["X-Excel-Acotado"], "1")
        _, h = self.leer(r)
        self.assertEqual(len(h["Solicitudes"]), 2)  # las hojas principales no pierden nada
        self.assertEqual([f[0] for f in h["Elementos de solicitudes"]], [self.s1["numero"]] * 2)
        self.assertEqual(len(h["Elementos de remisiones"]), 2)
        datos = dict(h["Filtros"])
        self.assertIn(f"faltan los de {self.s2['numero']} en adelante", datos["Aviso: elementos de solicitudes"])
        self.assertNotIn("Aviso: elementos de remisiones", datos)

    def test_personas_para_los_filtros(self):
        r = self.como(self.dir).get("/api/reportes/personas/").json()
        self.assertEqual([p["id"] for p in r["solicitantes"]], [self.op.pk])
        self.assertEqual([p["nombre"] for p in r["receptores"]], ["Ana Ruiz"])
