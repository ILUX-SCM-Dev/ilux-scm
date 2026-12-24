"""AUD-69: un dato mal formado responde 400 con un mensaje, nunca 500."""

from rest_framework.test import APIClient, APITestCase

from configuracion.models import Empresa
from cuentas.permisos import ADMIN
from cuentas.pruebas import usuario


class DatosMalFormadosTests(APITestCase):
    def setUp(self):
        self.c = APIClient(raise_request_exception=False)
        self.c.force_authenticate(usuario("adm", ADMIN))

    def rechaza(self, metodo, ruta, casos):
        for datos in casos:
            with self.subTest(ruta=ruta, datos=datos):
                kw = {} if metodo == "get" else {"format": "json"}
                r = getattr(self.c, metodo)(f"/api/{ruta}/", datos, **kw)
                self.assertEqual(r.status_code, 400, r.content[:200])
                self.assertTrue(r.json()["detail"])

    def test_filtros_de_proyectos_clientes_y_catalogo(self):
        self.rechaza("get", "proyectos", [{"cliente": "texto"}, {"cliente": "1.5"}, {"cliente": "²"}, {"q": "a\x00"}])
        self.rechaza("get", "clientes", [{"q": "a\x00"}])
        self.rechaza("get", "materiales", [{"search": "a\x00"}, {"tipo": "a\x00"}, {"grupo": "a\x00"}])

    def test_un_filtro_vacio_sigue_siendo_sin_filtro(self):
        for ruta in ("proyectos/?cliente=&q=", "clientes/?q=", "materiales/?search=&tipo=&grupo="):
            self.assertEqual(self.c.get(f"/api/{ruta}").status_code, 200, ruta)

    def test_un_superindice_no_es_un_numero(self):
        self.assertEqual(self.c.get("/api/despachos/", {"q": "²"}).status_code, 200)

    def test_version_de_la_configuracion(self):
        self.rechaza("patch", "configuracion", [{"version": v, "nombre": "X"} for v in ("x", {"a": 1}, [1], "²")])
        # Sin versión sigue siendo un choque (409): la pantalla estaba desactualizada
        self.assertEqual(self.c.patch("/api/configuracion/", {"nombre": "X"}, format="json").status_code, 409)
        v = Empresa.actual().version
        self.assertEqual(self.c.patch("/api/configuracion/", {"nombre": "X", "version": v}).status_code, 200)

    def test_un_cuerpo_que_no_es_un_objeto(self):
        for ruta in ("usuarios", "consecutivos", "solicitudes", "recepciones"):
            self.rechaza("post", ruta, [[], "x", [{"a": 1}], 5])

    def test_campos_de_usuario_que_no_son_texto(self):
        self.rechaza("post", "usuarios", [{"username": {"a": 1}}, {"username": [None]}, {"username": "a\x00b"}])
        u = usuario("ana", "OPERATIVO")
        self.rechaza("patch", f"usuarios/{u.pk}", [{"first_name": {"a": 1}}, {"last_name": [1]}, {"cedula": {"a": 1}}])
