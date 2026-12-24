"""Cola del celular: reenvíos sin duplicar y paquete para trabajar sin señal (#25)."""

import io
import uuid

from django.db.models import Value
from django.db.models.functions import Concat
from django.test import override_settings
from rest_framework.test import APIClient

from catalogo.models import Grupo, Material
from configuracion.models import Unidad
from cuentas.permisos import OPERATIVO
from cuentas.pruebas import usuario
from remisiones.tests import TMP_MEDIA, Base
from solicitudes.models import Solicitud

from .models import AccionSincronizada


class ConRemisiones(Base):
    """Datos de prueba de remisiones. Desde el #46 la cola se prueba con la acción que la usa todos los días: crear
    una solicitud (antes era la remisión del prototipo, que ya no existe)."""

    def setUp(self):
        self.c = APIClient()
        self.c.force_authenticate(self.op)  # almacén: no crea solicitudes
        self.oper = usuario("op_cola", OPERATIVO)
        self.co = APIClient()
        self.co.force_authenticate(self.oper)

    def payload(self, **kw):
        return {
            "id": str(uuid.uuid4()),
            "proyecto": self.proy.id,
            "fecha_requerida": "2030-01-10",
            "elementos": [{"material": self.cable.id, "cantidad": "12.5"}],
            **kw,
        }


@override_settings(MEDIA_ROOT=TMP_MEDIA)
class IdempotenciaTests(ConRemisiones):
    def test_reenviar_la_misma_accion_devuelve_la_misma_respuesta(self):
        clave = str(uuid.uuid4())
        p = self.payload()
        r1 = self.co.post("/api/solicitudes/", p, format="json", HTTP_IDEMPOTENCY_KEY=clave)
        self.assertEqual(r1.status_code, 201, r1.content)
        # Se cortó la señal antes de recibir la respuesta: el celular reenvía la misma acción
        r2 = self.co.post("/api/solicitudes/", p, format="json", HTTP_IDEMPOTENCY_KEY=clave)
        self.assertEqual((r2.status_code, r2["Idempotent-Replayed"]), (201, "true"))
        self.assertEqual(r2.json()["id"], r1.json()["id"])
        self.assertEqual(Solicitud.objects.count(), 1)
        self.assertEqual(AccionSincronizada.objects.get().estado_http, 201)

    def test_un_rechazo_tambien_se_guarda_y_se_repite_igual(self):
        clave = str(uuid.uuid4())
        malo = self.payload(proyecto=999999)
        r1 = self.co.post("/api/solicitudes/", malo, format="json", HTTP_IDEMPOTENCY_KEY=clave)
        r2 = self.co.post("/api/solicitudes/", malo, format="json", HTTP_IDEMPOTENCY_KEY=clave)
        self.assertEqual((r1.status_code, r2.status_code), (400, 400))
        self.assertEqual(r2["Idempotent-Replayed"], "true")

    def test_clave_invalida_o_de_otra_persona(self):
        r = self.co.post("/api/solicitudes/", self.payload(), format="json", HTTP_IDEMPOTENCY_KEY="no-uuid")
        self.assertEqual(r.status_code, 400)
        clave = str(uuid.uuid4())
        self.co.post("/api/solicitudes/", self.payload(), format="json", HTTP_IDEMPOTENCY_KEY=clave)
        otro = APIClient()
        otro.force_authenticate(usuario("op_otro", OPERATIVO))
        r = otro.post("/api/solicitudes/", self.payload(), format="json", HTTP_IDEMPOTENCY_KEY=clave)
        self.assertEqual(r.status_code, 409)

    def test_sin_cabecera_funciona_como_siempre(self):
        r = self.co.post("/api/solicitudes/", self.payload(), format="json")
        self.assertEqual(r.status_code, 201)
        self.assertFalse(AccionSincronizada.objects.exists())

    def test_limpiar_borra_las_viejas(self):
        from datetime import timedelta

        from django.core.management import call_command
        from django.utils import timezone

        self.co.post("/api/solicitudes/", self.payload(), format="json", HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))
        AccionSincronizada.objects.update(recibida_en=timezone.now() - timedelta(days=31))
        call_command("limpiar_sincronizacion", stdout=io.StringIO())
        self.assertFalse(AccionSincronizada.objects.exists())


class PaqueteTests(ConRemisiones):
    def test_trae_lo_necesario_para_trabajar_sin_senal(self):
        c = APIClient()
        c.force_authenticate(usuario("op1", OPERATIVO))
        d = c.get("/api/sincronizacion/paquete/").json()
        lleva = {"generado", "empresa", "unidades", "catalogo", "proyectos", "clientes", "remisiones"}
        self.assertEqual(set(d), lleva | {"catalogo_huella"})
        self.assertTrue({self.cable.codigo, self.tornillo.codigo} <= {m["codigo"] for m in d["catalogo"]})
        self.assertIn("MT", {u["codigo"] for u in d["unidades"]})
        self.assertEqual(APIClient().get("/api/sincronizacion/paquete/").status_code, 401)

    def test_el_catalogo_solo_baja_si_cambio(self):
        """AUD-81: es casi todo el peso de la copia sin señal y se pedía completo con cada cambio de una remisión."""
        c = APIClient()
        c.force_authenticate(usuario("op1", OPERATIVO))

        def pedir(huella=""):
            return c.get("/api/sincronizacion/paquete/", {"catalogo": huella}).json()

        d = pedir()
        self.assertTrue(d["catalogo"])
        igual = pedir(d["catalogo_huella"])
        self.assertIsNone(igual["catalogo"])
        self.assertEqual(igual["catalogo_huella"], d["catalogo_huella"])

        otro = Material.objects.create(codigo="NUEVO-1", nombre="Elemento", unidad="MT", grupo=self.cable.grupo)
        cambios = {  # sin pasar por la app: tampoco así se queda viejo
            "elemento nuevo": lambda: None,
            "nombre": lambda: Material.objects.filter(pk=otro.pk).update(nombre="Otro nombre"),
            "unidad": lambda: Material.objects.filter(pk=otro.pk).update(unidad="KG"),
            "nombre del grupo": lambda: Grupo.objects.update(nombre=Concat("nombre", Value(" (cambiado)"))),
            "admite decimales": lambda: Unidad.objects.filter(codigo="MT").update(admite_decimales=False),
            "archivado": lambda: Material.objects.filter(pk=otro.pk).update(activo=False),
        }
        huella = d["catalogo_huella"]
        for que, cambiar in cambios.items():
            with self.subTest(que):
                cambiar()
                d = pedir(huella)
                self.assertTrue(d["catalogo"], "tenía que bajar de nuevo")
                self.assertNotEqual(d["catalogo_huella"], huella)
                huella = d["catalogo_huella"]

    def test_login_y_yo_dicen_hasta_cuando_vale_la_sesion(self):
        c = APIClient()
        r = c.post("/api/auth/login/", {"username": "op", "password": "x"}, format="json").json()
        self.assertIn("sesion_vence", r["user"])
        self.assertIn("sesion_vence", c.get("/api/auth/yo/").json())


class HuellaTests(ConRemisiones):
    """AUD-06: la misma Idempotency-Key solo repite la MISMA operación (usuario, método, ruta y contenido)."""

    def setUp(self):
        super().setUp()
        self.op2 = usuario("opx", OPERATIVO)
        self.c2 = APIClient()
        self.c2.force_authenticate(self.op2)

    def crear(self, clave, **extra):
        from proyectos.pruebas import proyecto

        datos = {"id": str(uuid.uuid4()), "proyecto": proyecto("Obra H", cliente="Cli H").id, **extra}
        return datos, self.c2.post("/api/solicitudes/", datos, format="json", HTTP_IDEMPOTENCY_KEY=clave)

    def test_misma_clave_y_mismo_contenido_repite(self):
        clave = str(uuid.uuid4())
        datos, r1 = self.crear(clave)
        r2 = self.c2.post("/api/solicitudes/", datos, format="json", HTTP_IDEMPOTENCY_KEY=clave)
        self.assertEqual((r1.status_code, r2.status_code, r2["Idempotent-Replayed"]), (201, 201, "true"))

    def test_misma_clave_en_otra_ruta_no_devuelve_la_respuesta_vieja(self):
        from solicitudes.models import Solicitud

        clave = str(uuid.uuid4())
        datos, _ = self.crear(clave)
        r = self.c2.post(f"/api/solicitudes/{datos['id']}/enviar/", {}, format="json", HTTP_IDEMPOTENCY_KEY=clave)
        self.assertEqual((r.status_code, r.json()["codigo"]), (422, "clave_reutilizada"))
        self.assertFalse(r.has_header("Idempotent-Replayed"))
        self.assertEqual(Solicitud.objects.get(pk=datos["id"]).estado, "EN_ELABORACION")

    def test_misma_clave_con_otro_contenido_u_otro_metodo(self):
        clave = str(uuid.uuid4())
        datos, _ = self.crear(clave)
        r = self.c2.post(
            "/api/solicitudes/", {**datos, "observaciones": "otra"}, format="json", HTTP_IDEMPOTENCY_KEY=clave
        )
        self.assertEqual((r.status_code, r.json()["codigo"]), (422, "clave_reutilizada"))
        r = self.c2.patch(f"/api/solicitudes/{datos['id']}/", {"version": 1}, format="json", HTTP_IDEMPOTENCY_KEY=clave)
        self.assertEqual(r.status_code, 422)

    def test_el_orden_de_las_llaves_no_cambia_la_huella(self):
        from rest_framework.parsers import JSONParser
        from rest_framework.request import Request
        from rest_framework.test import APIRequestFactory

        from .idempotencia import huella_de

        f = APIRequestFactory()
        a = Request(f.post("/x/", {"a": 1, "b": [1, 2]}, format="json"), parsers=[JSONParser()])
        b = Request(f.post("/x/", {"b": [1, 2], "a": 1}, format="json"), parsers=[JSONParser()])
        c = Request(f.post("/x/", {"b": [2, 1], "a": 1}, format="json"), parsers=[JSONParser()])
        self.assertEqual(huella_de(a), huella_de(b))
        self.assertNotEqual(huella_de(a), huella_de(c))

    def test_registros_viejos_sin_huella_comparan_metodo_y_ruta(self):
        clave = uuid.uuid4()
        AccionSincronizada.objects.create(
            clave=clave, usuario=self.op2, metodo="POST", ruta="/api/solicitudes/", estado_http=201, respuesta={"x": 1}
        )
        r = self.c2.post("/api/solicitudes/", {"z": 1}, format="json", HTTP_IDEMPOTENCY_KEY=str(clave))
        self.assertEqual((r.status_code, r.json()), (201, {"x": 1}))
        r = self.c2.post("/api/solicitudes/otra/", {}, format="json", HTTP_IDEMPOTENCY_KEY=str(clave))
        self.assertIn(r.status_code, (404, 405, 422))

    def test_clave_de_otro_usuario_da_codigo_estable(self):
        clave = str(uuid.uuid4())
        datos, _ = self.crear(clave)
        r = self.c.post("/api/solicitudes/", datos, format="json", HTTP_IDEMPOTENCY_KEY=clave)
        # self.c es almacén (no crea solicitudes), pero la clave ajena se corta antes
        self.assertEqual((r.status_code, r.json()["codigo"]), (409, "clave_ajena"))


class CodigoDeErrorTests(ConRemisiones):
    """AUD-01: el JSON de error lleva un `codigo` estable que la cola usa para decidir si reintenta."""

    def test_errores_llevan_codigo(self):
        r = APIClient().get("/api/solicitudes/")
        self.assertEqual(r.json()["codigo"], "not_authenticated")
        r = self.co.post("/api/solicitudes/", {"id": "x"}, format="json")
        self.assertEqual((r.status_code, r.json()["codigo"]), (400, "validacion"))
        from remisiones.api_errors import manejador

        from .idempotencia import EnProceso

        resp = manejador(EnProceso(), {})
        self.assertEqual((resp.status_code, resp.data["codigo"]), (409, "en_proceso"))
