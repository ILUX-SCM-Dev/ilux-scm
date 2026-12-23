"""Consulta de la bitácora (§12, #54). #165: historial de una remisión, desde la preparación hasta el soporte de su
recepción, solo para quien ve la bitácora. #166: bitácora general con filtros. Datos sintéticos."""

import datetime
from unittest import mock

from django.core.exceptions import PermissionDenied
from django.test import RequestFactory
from rest_framework.test import APIClient, APITestCase

from auditoria.models import Registro
from auditoria.servicios import registrar
from cuentas.permisos import ADMIN, ALMACEN, DIRECTOR, LIDER, OPERATIVO
from cuentas.pruebas import usuario
from recepcion.models import Recepcion
from recepcion.tests_soporte import Recibida
from remisiones.models import Remision


class HistorialRemisionTests(Recibida, APITestCase):
    def historial(self, d, u=None):
        return self.como(u or self.lider).get(f"/api/despachos/{d['id']}/historial/")

    def test_de_la_preparacion_al_soporte_armado_despues_de_la_firma(self):
        d, rec = self.recibida()
        Recepcion.objects.filter(pk=rec.pk).update(pdf_oficial=None, pdf_sha256="")  # como antes del #51
        self.assertEqual(self.como(self.op2).get(f"/api/recepciones/{rec.pk}/pdf/").status_code, 200)
        r = self.historial(d)
        self.assertEqual(r.status_code, 200, r.content)
        h = r.json()
        self.assertEqual([x["accion"] for x in h], ["CREAR", "MODIFICAR", "GENERAR", "DESPACHAR", "RECIBIR", "GENERAR"])
        despacho = h[3]
        self.assertEqual(despacho["usuario_nombre"], "Andrés")
        self.assertEqual(despacho["accion_nombre"], "Despachó")
        self.assertEqual(despacho["cambios"]["estado"], ["Generada", "Despachada"])
        self.assertEqual(despacho["cambios"]["conductor"], [None, "Luis"])
        self.assertEqual(h[4]["usuario_nombre"], "Ana Ruiz")  # quien recibió con su sesión (D16)
        self.assertTrue(h[5]["cambios"]["despues_de_la_firma"])
        # Sin IP ni dispositivo: eso es de la bitácora general (#166)
        self.assertEqual(set(h[0]), {"fecha", "usuario_nombre", "accion", "accion_nombre", "cambios", "detalle"})

    def test_no_trae_lo_de_otra_remision_ni_lo_de_su_solicitud(self):
        s = self.autorizada()
        una = self.remision(s, [{"material": self.cable.id, "cantidad": "2"}])
        otra = self.remision(s, [{"material": self.tubo.id, "cantidad": "1"}])
        h = self.historial(una).json()
        # Ni la otra remisión ni los cambios de estado de la solicitud (cada documento muestra el suyo)
        self.assertEqual([x["accion"] for x in h], ["CREAR", "MODIFICAR", "GENERAR"])
        self.assertEqual(h[2]["cambios"]["numero"], Remision.objects.get(pk=una["id"]).numero_texto)
        self.assertNotIn(Remision.objects.get(pk=otra["id"]).numero_texto, str(h))

    def test_solo_para_quien_ve_la_bitacora(self):
        _, d = self.despachada()
        for u, codigo in (
            (self.lider, 200),
            (self.dir, 200),
            (self.admin, 200),
            (self.alm, 404),  # ve la remisión, pero no la bitácora
            (self.op, 404),
            (self.op2, 404),
        ):
            self.assertEqual(self.historial(d, u).status_code, codigo, u.username)
        self.assertIn(APIClient().get(f"/api/despachos/{d['id']}/historial/").status_code, (401, 403))

    def test_una_remision_que_no_existe_da_404(self):
        r = self.como(self.lider).get("/api/despachos/00000000-0000-0000-0000-000000000000/historial/")
        self.assertEqual(r.status_code, 404)

    def test_consultar_no_escribe_en_la_bitacora(self):
        _, d = self.despachada()
        antes = Registro.objects.count()
        self.historial(d)
        self.historial(d, self.dir)
        self.assertEqual(Registro.objects.count(), antes)

    def test_la_regla_vive_en_la_capa_de_servicios(self):
        from auditoria import consulta
        from remisiones import despacho

        _, d = self.despachada()
        rem = Remision.objects.get(pk=d["id"])
        for u in (self.alm, self.op):
            with self.assertRaises(PermissionDenied):
                despacho.historial(u, rem)
            with self.assertRaises(PermissionDenied):
                consulta.historial(u, rem)
        self.assertTrue(despacho.historial(self.dir, rem).exists())


def en(texto):
    """Una hora de Colombia (UTC−5) como datetime con zona."""
    return datetime.datetime.fromisoformat(texto).replace(tzinfo=datetime.timezone(datetime.timedelta(hours=-5)))


class BitacoraTests(APITestCase):
    """#166: bitácora general con filtros para Líder, Director y Administrador (matriz de 03-permisos)."""

    def setUp(self):
        self.lider = usuario("lider", LIDER, first_name="Laura")
        self.dir = usuario("dir", DIRECTOR)
        self.admin = usuario("adm", ADMIN)
        self.alm = usuario("alm", ALMACEN)
        self.op = usuario("op", OPERATIVO, first_name="Oscar")
        self.ex = usuario("ex", ALMACEN, first_name="Ex", last_name="Empleado")
        sol = {"modelo": "solicitudes.Solicitud", "objeto_id": "s1", "objeto_texto": "SOL-2030-0001"}
        self.r1 = self.reg("2030-01-05T23:30", Registro.Accion.CREAR, usuario=self.op, **sol)
        self.r2 = self.reg("2030-01-06T08:00", Registro.Accion.FIRMAR, usuario=self.lider, **sol)
        pedido = RequestFactory().get("/", REMOTE_ADDR="10.0.0.9", HTTP_USER_AGENT="Navegador de prueba")
        self.r3 = self.reg("2030-01-06T09:00", Registro.Accion.INICIO_FALLIDO, usuario_texto="intruso", request=pedido)
        self.r4 = self.reg(
            "2030-01-07T10:00",
            Registro.Accion.ANULAR,
            usuario=self.ex,
            modelo="remisiones.Remision",
            objeto_id="r1",
            objeto_texto="Remisión 5121",
            detalle="Obra equivocada",
        )
        self.ex.is_active = False  # se desactiva después de actuar: su historial sigue ahí
        self.ex.save()

    def reg(self, hora, accion, **kw):
        with mock.patch("django.utils.timezone.now", return_value=en(hora)):
            return registrar(accion, **kw)

    def como(self, u):
        c = APIClient()
        c.force_authenticate(u)
        return c

    def ids(self, consulta="", u=None):
        r = self.como(u or self.dir).get(f"/api/bitacora/{consulta}")
        self.assertEqual(r.status_code, 200, r.content)
        return [x["id"] for x in r.json()["results"]]

    def test_solo_lider_director_y_administrador(self):
        for u, codigo in ((self.lider, 200), (self.dir, 200), (self.admin, 200), (self.alm, 403), (self.op, 403)):
            for ruta in ("/api/bitacora/", "/api/bitacora/opciones/"):
                self.assertEqual(self.como(u).get(ruta).status_code, codigo, (u.username, ruta))
        self.assertIn(APIClient().get("/api/bitacora/").status_code, (401, 403))

    def test_cada_filtro_y_combinados(self):
        r1, r2, r3, r4 = (x.pk for x in (self.r1, self.r2, self.r3, self.r4))
        self.assertEqual(self.ids(), [r4, r3, r2, r1])  # del más nuevo al más viejo
        self.assertEqual(self.ids(f"?usuario={self.lider.pk}"), [r2])
        self.assertEqual(self.ids("?accion=FIRMAR,ANULAR"), [r4, r2])
        self.assertEqual(self.ids("?modelo=remisiones.Remision"), [r4])
        self.assertEqual(self.ids("?modelo=sistema"), [r3])  # sin objeto: inicios de sesión, exportaciones
        self.assertEqual(self.ids("?objeto=s1"), [r2, r1])
        self.assertEqual(self.ids("?q=equivocada"), [r4])  # en el detalle
        self.assertEqual(self.ids("?q=intruso"), [r3])  # lo que se escribió al intentar entrar
        self.assertEqual(self.ids("?q=5121"), [r4])  # en el objeto
        self.assertEqual(self.ids(f"?usuario={self.op.pk}&accion=FIRMAR"), [])

    def test_las_fechas_son_dias_de_colombia(self):
        # r1 fue a las 11:30 p. m. del 5 en Colombia (4:30 a. m. del 6 en UTC): cuenta en el 5
        self.assertEqual(self.ids("?desde=2030-01-05&hasta=2030-01-05"), [self.r1.pk])
        self.assertEqual(self.ids("?desde=2030-01-06&hasta=2030-01-06"), [self.r3.pk, self.r2.pk])
        self.assertEqual(self.ids("?desde=2030-01-07"), [self.r4.pk])
        self.assertEqual(self.ids("?hasta=2030-01-05"), [self.r1.pk])

    def test_un_filtro_que_no_vale_dice_cual(self):
        for consulta, campo in (
            ("?accion=VOLAR", "accion"),
            ("?desde=2030-01-07&hasta=2030-01-06", "hasta"),
            ("?usuario=abc", "usuario"),
            ("?modelo=nada.Inventado", "modelo"),
            ("?desde=ayer", "desde"),
        ):
            r = self.como(self.lider).get(f"/api/bitacora/{consulta}")
            self.assertEqual(r.status_code, 400, consulta)
            self.assertEqual(r.json()["codigo"], "validacion")
            self.assertIn(campo, r.json()["errores"], consulta)

    def test_de_a_50_sin_repetir_filas(self):
        for i in range(55):
            self.reg("2030-01-08T12:00", Registro.Accion.MODIFICAR, usuario=self.admin, objeto_texto=f"Cosa {i}")
        c = self.como(self.admin)
        p1 = c.get("/api/bitacora/").json()
        self.assertEqual((p1["count"], len(p1["results"])), (59, 50))
        self.assertTrue(p1["next"])
        p2 = c.get("/api/bitacora/?page=2").json()
        self.assertEqual(len(p2["results"]), 9)
        todos = [x["id"] for x in p1["results"] + p2["results"]]
        self.assertEqual(len(set(todos)), 59)  # la misma hora en 55 filas: el orden por id no repite ni salta

    def test_trae_ip_dispositivo_objeto_y_tipo(self):
        filas = {x["id"]: x for x in self.como(self.dir).get("/api/bitacora/").json()["results"]}
        fallo = filas[self.r3.pk]
        self.assertEqual((fallo["ip"], fallo["dispositivo"]), ("10.0.0.9", "Navegador de prueba"))
        self.assertEqual((fallo["usuario_nombre"], fallo["modelo_nombre"]), ("intruso", "Sesión y sistema"))
        anulada = filas[self.r4.pk]
        self.assertEqual(anulada["modelo_nombre"], "Remisión")
        self.assertEqual((anulada["objeto_id"], anulada["objeto_texto"]), ("r1", "Remisión 5121"))
        self.assertEqual(anulada["usuario_nombre"], "Ex Empleado")

    def test_la_cedula_nunca_sale_completa(self):
        r = self.como(self.admin).post(
            "/api/usuarios/",
            {
                "username": "ana.perez",
                "first_name": "Ana",
                "last_name": "Pérez",
                "perfil": OPERATIVO,
                "cedula": "1000000123",
            },
            format="json",
        )
        self.assertEqual(r.status_code, 201, r.content)
        texto = self.como(self.dir).get("/api/bitacora/?modelo=auth.User").content.decode()
        self.assertIn("••••0123", texto)  # D31
        self.assertNotIn("1000000123", texto)

    def test_opciones_para_los_filtros(self):
        o = self.como(self.lider).get("/api/bitacora/opciones/").json()
        self.assertIn({"valor": "FIRMAR", "nombre": "Firmó"}, o["acciones"])
        self.assertEqual(
            {(m["valor"], m["nombre"]) for m in o["modelos"]},
            {
                ("solicitudes.Solicitud", "Solicitud"),
                ("remisiones.Remision", "Remisión"),
                ("sistema", "Sesión y sistema"),
            },
        )
        personas = {p["nombre"]: p["activo"] for p in o["personas"]}
        self.assertEqual(personas, {"Laura": True, "Oscar": True, "Ex Empleado": False})  # almacén nunca actuó

    def test_solo_lectura(self):
        antes = Registro.objects.count()
        c = self.como(self.admin)
        for metodo in (c.post, c.put, c.patch, c.delete):
            self.assertEqual(metodo("/api/bitacora/", {}, format="json").status_code, 405)
        c.get("/api/bitacora/")
        c.get("/api/bitacora/opciones/")
        self.assertEqual(Registro.objects.count(), antes)  # consultar no se registra

    def test_la_regla_vive_en_la_capa_de_servicios(self):
        from auditoria import consulta

        for u in (self.alm, self.op):
            with self.assertRaises(PermissionDenied):
                consulta.bitacora(u, {})
            with self.assertRaises(PermissionDenied):
                consulta.opciones(u)
