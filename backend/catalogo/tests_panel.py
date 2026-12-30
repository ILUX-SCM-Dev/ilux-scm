"""Panel de catálogo: importador con vista previa, bitácora y exportación completa (#67)."""

import io
import tempfile
from pathlib import Path
from unittest import mock

from django.core.management import CommandError, call_command
from django.test import TestCase
from openpyxl import load_workbook
from rest_framework.test import APIClient

from auditoria.models import Registro
from cuentas.permisos import ADMIN, ALMACEN, DIRECTOR, LIDER, OPERATIVO
from cuentas.pruebas import usuario

from .models import Grupo, Material


def archivo(filas, encabezado="codigo,nombre,grupo,unidad,tipo", nombre="cat.csv", sep=","):
    f = io.BytesIO(("﻿" + "\n".join([encabezado, *filas])).replace(",", sep).encode())
    f.name = nombre
    return f


class ImportadorTests(TestCase):
    def setUp(self):
        self.c = APIClient()
        self.c.force_authenticate(usuario("lid", LIDER))
        g = Grupo.objects.create(nombre="CABLES")
        Material.objects.create(codigo="100", nombre="Cable 12", grupo=g, unidad="MT")
        Material.objects.create(codigo="200", nombre="Viejo", grupo=g, unidad="UNIDAD")

    def subir(self, f, **extra):
        return self.c.post("/api/catalogo/importar/", {"archivo": f, **extra}, format="multipart")

    def test_vista_previa_no_cambia_nada_y_resume(self):
        r = self.subir(
            archivo(["100,Cable 12 AWG,CABLES,MT,", "300,Guantes,EPP,UNIDAD,EQUIPO"]),
            vista_previa="1",
            desactivar_faltantes="1",
        )
        self.assertEqual(r.status_code, 200, r.content)
        d = r.json()
        self.assertEqual(
            d["resumen"],
            {"nuevos": 1, "actualizados": 1, "sin_cambios": 0, "a_archivar": 1, "errores": 0, "filas": 2},
        )
        cambio = next(m for m in d["muestra"] if m["codigo"] == "100")
        self.assertEqual(cambio["cambios"]["nombre"], ["Cable 12", "CABLE 12 AWG"])  # en mayúscula, como a mano
        self.assertEqual(Material.objects.get(codigo="100").nombre, "Cable 12")  # no cambió nada
        self.assertFalse(Material.objects.filter(codigo="300").exists())
        self.assertFalse(Registro.objects.filter(accion=Registro.Accion.IMPORTAR).exists())

    def test_importar_deja_lo_mismo_que_crear_a_mano(self):
        # AUD-137: «Cables» no crea otro grupo al lado de «CABLES», el vacío es VARIOS y los nombres van en mayúscula
        filas = ["300,cable 14 ñ,Cables,MT,", "301,Cinta, cables ,UNIDAD,", "302,Guante,,UNIDAD,", "303,A,Epp,UNIDAD,"]
        d = self.subir(archivo(filas), vista_previa="1").json()
        self.assertEqual(d["grupos_nuevos"], ["EPP", "VARIOS"])
        self.assertEqual(self.subir(archivo(filas)).status_code, 200)
        hay = Material.objects.filter(codigo__startswith="30").order_by("codigo")
        self.assertEqual(
            list(hay.values_list("nombre", "grupo__nombre")),
            [("CABLE 14 Ñ", "CABLES"), ("CINTA", "CABLES"), ("GUANTE", "VARIOS"), ("A", "EPP")],
        )
        self.assertEqual(list(Grupo.objects.values_list("nombre", flat=True)), ["CABLES", "EPP", "VARIOS"])
        a_mano = {"codigo": "304", "nombre": "cable 14 ñ", "grupo_nombre": "Cables", "unidad": "MT", "tipo": "MATERIAL"}
        r = self.c.post("/api/materiales/", a_mano, format="json").json()
        self.assertEqual((r["nombre"], r["grupo"]), ("CABLE 14 Ñ", "CABLES"))
        # Importar el mismo archivo otra vez no cambia nada
        d = self.subir(archivo(filas), vista_previa="1").json()
        self.assertEqual((d["resumen"]["sin_cambios"], d["grupos_nuevos"]), (4, []))

    def test_un_grupo_guardado_en_minuscula_se_reutiliza(self):
        viejo = Grupo.objects.create(nombre="Tuberia")  # lo dejó una importación de antes
        d = self.subir(archivo(["300,Tubo,TUBERIA,UNIDAD,"]), vista_previa="1").json()
        self.assertEqual(d["grupos_nuevos"], [])
        self.subir(archivo(["300,Tubo,TUBERIA,UNIDAD,"]))
        self.assertEqual(Material.objects.get(codigo="300").grupo, viejo)

    def test_errores_por_fila_y_no_aplica_si_hay_errores(self):
        f = archivo(["400,,CABLES,MT,", "401,A,G,GALON,", "402,B,G,UNIDAD,PIEZA", "403,C,G,UNIDAD,", "403,D,G,UNIDAD,"])
        d = self.subir(f, vista_previa="1").json()
        self.assertEqual(d["resumen"]["errores"], 5)
        self.assertEqual([e["fila"] for e in d["errores"]], [2, 3, 4, 5, 6])
        self.assertIn("GALON", d["errores"][1]["motivo"])
        r = self.subir(archivo(["400,,CABLES,MT,"]))
        self.assertEqual(r.status_code, 400)
        self.assertFalse(Material.objects.filter(codigo="400").exists())

    def test_una_fila_que_no_cabe_es_un_error_de_esa_fila_y_no_un_500(self):
        filas = [f"400,{'N' * 256},CABLES,MT,", f"{'4' * 21},A,CABLES,MT,", f"402,B,{'G' * 81},MT,"]
        d = self.subir(archivo(filas), vista_previa="1").json()
        self.assertEqual([e["fila"] for e in d["errores"]], [2, 3, 4])
        self.assertIn("El nombre tiene más de 255 letras", d["errores"][0]["motivo"])
        self.assertEqual(self.subir(archivo(filas)).status_code, 400)

    def consola(self, filas, *opciones):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "catalogo.csv"
            ruta.write_bytes(archivo(filas).getvalue())
            salida = io.StringIO()
            try:
                call_command("importar_catalogo", str(ruta), *opciones, stdout=salida, no_color=True)
            except CommandError as e:
                return salida.getvalue(), str(e)
        return salida.getvalue(), ""

    def test_vista_previa_por_consola_dice_que_haria_y_no_guarda(self):
        antes = list(Material.objects.order_by("codigo").values())
        dice, error = self.consola(
            ["100,Cable 12 AWG,CABLES,MT,", "300,Guantes,EPP,UNIDAD,EQUIPO"], "--vista-previa", "--desactivar-faltantes"
        )
        self.assertEqual(error, "")
        self.assertIn("Nuevos: 1   Cambian: 1   Iguales: 0", dice)
        self.assertIn("Se archivarían 1", dice)
        self.assertIn("Grupos que se crearían: EPP", dice)
        self.assertIn("nombre: Cable 12 → CABLE 12 AWG", dice)
        self.assertEqual(list(Material.objects.order_by("codigo").values()), antes)
        self.assertFalse(Grupo.objects.filter(nombre="EPP").exists())

    def test_vista_previa_por_consola_explica_cada_fila_mala_y_termina_con_error(self):
        dice, error = self.consola(["400,,CABLES,MT,", "401,A,G,GALON,", "402,B,G,GALON,"], "--vista-previa")
        self.assertIn("corregir", error)
        self.assertIn("2 × Unidad desconocida: GALON", dice)
        self.assertIn("Fila 2 [400]: Falta el código o el nombre", dice)

    def test_aplicar_queda_en_la_bitacora_y_avisa_en_vivo(self):
        with mock.patch("catalogo.views.publicar") as pub, self.captureOnCommitCallbacks(execute=True):
            r = self.subir(archivo(["300,Guantes,EPP,unidad,EQUIPO"], sep=";"))  # punto y coma y minúsculas
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(Material.objects.get(codigo="300").tipo, "EQUIPO")
        reg = Registro.objects.get(accion=Registro.Accion.IMPORTAR)
        self.assertEqual(reg.cambios["nuevos"], 1)
        pub.assert_called_with("catalogo.cambio", "*", todos=True)

    def test_acepta_el_formato_del_sistema_contable(self):
        enc = "sc_detalle_articulo,sc_detalle_grupo,k_sc_codigo_articulo,sc_tipo_unidad"
        r = self.subir(archivo(["Toma doble,TOMAS,609009-1,UNIDAD"], encabezado=enc))
        self.assertEqual(r.json()["creados"], 1)

    def test_solo_lider_y_admin(self):
        c = APIClient()
        c.force_authenticate(usuario("al", ALMACEN))
        r = c.post("/api/catalogo/importar/", {"archivo": archivo(["1,A,G,UNIDAD,"])}, format="multipart")
        self.assertEqual(r.status_code, 403)


class EdicionTests(TestCase):
    def test_corregir_cada_campo_queda_en_la_bitacora_y_el_codigo_sigue(self):
        # AUD-137: lo que manda «Editar», un campo a la vez
        m = Material.objects.create(
            codigo="100", nombre="CABLE 12", grupo=Grupo.objects.create(nombre="CABLES"), unidad="MT"
        )
        ruta = f"/api/materiales/{m.pk}/"
        c = APIClient()
        for cuerpo, campo, cambio in (
            ({"nombre": "cable 14"}, "nombre", ["CABLE 12", "CABLE 14"]),
            ({"grupo_nombre": "alambres"}, "grupo", ["CABLES", "ALAMBRES"]),
            ({"unidad": "UNIDAD"}, "unidad", ["MT", "UNIDAD"]),
            ({"tipo": "EQUIPO"}, "tipo", ["MATERIAL", "EQUIPO"]),
        ):
            with self.subTest(campo):
                for perfil in (ALMACEN, OPERATIVO, DIRECTOR):
                    c.force_authenticate(usuario(f"{campo}-{perfil}"[:30], perfil))
                    self.assertEqual(c.patch(ruta, cuerpo, format="json").status_code, 403)
                c.force_authenticate(usuario(f"{campo}-lid", LIDER))
                r = c.patch(ruta, cuerpo, format="json")
                self.assertEqual((r.status_code, r.json()[campo], r.json()["codigo"]), (200, cambio[1], "100"))
                hecho = Registro.objects.latest("id").cambios
                self.assertEqual(list(hecho), [campo])
                self.assertEqual([v["texto"] if campo == "grupo" else v for v in hecho[campo]], cambio)

    def test_crear_y_archivar_quedan_en_la_bitacora(self):
        c = APIClient()
        c.force_authenticate(usuario("lid", LIDER))
        nuevo = {"codigo": "X1", "nombre": "Pinza", "unidad": "UNIDAD", "tipo": "HERRAMIENTA"}
        r = c.post("/api/materiales/", nuevo, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        rp = c.patch(f"/api/materiales/{r.json()['id']}/", {"activo": False}, format="json")
        self.assertEqual(rp.status_code, 200, rp.content)
        acciones = list(
            Registro.objects.filter(modelo="catalogo.Material").order_by("id").values_list("accion", flat=True)
        )
        self.assertEqual(acciones, [Registro.Accion.CREAR, Registro.Accion.MODIFICAR])
        self.assertEqual(Registro.objects.order_by("id").last().cambios["activo"], [True, False])
        # Archivado no es borrado: sigue existiendo para los documentos viejos
        self.assertTrue(Material.objects.filter(codigo="X1", activo=False).exists())
        self.assertEqual(c.delete(f"/api/materiales/{r.json()['id']}/").status_code, 405)


class ExportarTests(TestCase):
    def test_el_admin_descarga_todo_sin_contrasenas(self):
        c = APIClient()
        c.force_authenticate(usuario("adm", ADMIN))
        usuario("op", "OPERATIVO", first_name="Omar")
        r = c.get("/api/exportar/")
        self.assertEqual(r.status_code, 200)
        wb = load_workbook(io.BytesIO(r.content))
        self.assertEqual(
            wb.sheetnames,
            [
                "Empresa",
                "Unidades",
                "Catálogo",
                "Clientes",
                "Proyectos",
                "Usuarios",
                "Solicitudes",
                "Ítems de solicitud",
                "Remisiones",
                "Ítems de remisión",
                "Bitácora",
            ],
        )
        texto = " ".join(str(c.value) for ws in wb for fila in ws.iter_rows() for c in fila)
        self.assertNotIn("argon2", texto)
        self.assertIn("Omar", texto)
        self.assertTrue(Registro.objects.filter(detalle="Exportación completa de los datos").exists())

    def test_solo_el_administrador(self):
        c = APIClient()
        c.force_authenticate(usuario("lid", LIDER))
        self.assertEqual(c.get("/api/exportar/").status_code, 403)
