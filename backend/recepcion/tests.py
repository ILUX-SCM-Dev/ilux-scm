"""Recepción con QR, confirmación por elemento y firma (#48, #49, #50). Datos sintéticos."""

import tempfile
import threading
import time
import uuid
from datetime import UTC, datetime
from unittest import mock

from django.db import OperationalError, connection
from django.test import TransactionTestCase, override_settings
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient, APITestCase

from auditoria.models import ImagenFirma, Registro
from cuentas.permisos import OPERATIVO
from cuentas.pruebas import usuario
from notificaciones.models import Notificacion
from proyectos.tests_concurrencia import en_hilos
from remisiones.documentos import token_qr
from remisiones.models import Remision
from remisiones.tests import png_b64
from remisiones.tests_auditoria4 import Ayudas
from sincronizacion.models import AccionSincronizada

from . import documentos
from .models import Recepcion

FIRMA = png_b64()
MEDIA = tempfile.mkdtemp()  # las firmas de prueba no van a la carpeta real


class Base(Ayudas):
    def setUp(self):
        super().setUp()
        self.op2 = usuario("op2", OPERATIVO, first_name="Ana", last_name="Ruiz")

    def despachada(self, elementos=None):
        s = self.autorizada()
        g = self.remision(
            s,
            elementos or [{"material": self.cable.id, "cantidad": "5.25"}, {"material": self.tubo.id, "cantidad": "2"}],
        )
        d = (
            self.como(self.alm)
            .post(f"/api/despachos/{g['id']}/despachar/", {"version": g["version"], "conductor": "Luis"}, format="json")
            .json()
        )
        return s, d

    def escanear(self, d, u=None):
        rem = Remision.objects.get(pk=d["id"])
        return self.como(u or self.op2).get(f"/api/recepciones/remision/{token_qr(rem)}/")

    def recibir(self, r, resultados=None, u=None, cabeceras=None, firma=FIRMA, version=None):
        cuerpo = {
            "id": str(uuid.uuid4()),
            "remision": r["id"],
            "version": version or r["version"],
            "firmada_en": "2030-01-06T15:00:00-05:00",
            "elementos": resultados or [{"elemento": e["id"], "resultado": "RECIBIDO"} for e in r["elementos"]],
            "firma": firma,
        }
        return self.como(u or self.op2).post("/api/recepciones/", cuerpo, format="json", **(cabeceras or {})), cuerpo


@override_settings(MEDIA_ROOT=MEDIA)
class RecibirTests(Base, APITestCase):
    def test_cualquier_operativo_escanea_ve_todo_y_recibe_sin_novedades(self):
        s, d = self.despachada()
        r = self.escanear(d)
        self.assertEqual(r.status_code, 200, r.content)
        q = r.json()
        self.assertEqual((q["numero_texto"], q["conductor"], len(q["elementos"])), (d["numero_texto"], "Luis", 2))
        self.assertIsNone(q["recepcion"])
        res, _ = self.recibir(q)
        self.assertEqual(res.status_code, 201, res.content)
        rem = Remision.objects.get(pk=d["id"])
        self.assertEqual(rem.estado, "RECIBIDA")
        rec = rem.recepcion
        self.assertEqual((rec.receptor, rec.con_novedades, rec.version.numero), (self.op2, False, 1))
        self.assertEqual([str(x.recibido) for x in rec.elementos.order_by("elemento__orden")], ["5.25", "2.00"])
        reg = Registro.objects.get(objeto_id=d["id"], accion="RECIBIR")
        self.assertEqual(reg.cambios["firma_sha256"], rec.firma_sha256)
        self.assertIsNotNone(reg.fecha_dispositivo)
        destinos = set(
            Notificacion.objects.filter(tipo="remision.recibida").values_list("destinatario__username", flat=True)
        )
        self.assertTrue({self.op.username, self.alm.username, self.lider.username} <= destinos)
        # El detalle de almacén muestra la recepción
        det = self.como(self.alm).get(f"/api/despachos/{d['id']}/").json()
        self.assertEqual(det["recepcion"]["receptor_nombre"], "Ana Ruiz")

    def test_con_novedad_pide_descripcion_y_cantidad_real(self):
        _, d = self.despachada()
        q = self.escanear(d).json()
        cable, tubo = q["elementos"]
        malo, _ = self.recibir(
            q,
            [
                {"elemento": cable["id"], "resultado": "NOVEDAD", "recibido": "5"},
                {"elemento": tubo["id"], "resultado": "RECIBIDO"},
            ],
        )
        self.assertEqual(malo.status_code, 400)  # falta la descripción
        sin_cant, _ = self.recibir(
            q,
            [
                {"elemento": cable["id"], "resultado": "NOVEDAD", "novedad": "Llegó cortado"},
                {"elemento": tubo["id"], "resultado": "RECIBIDO"},
            ],
        )
        self.assertEqual(sin_cant.status_code, 400)
        decimal_mal, _ = self.recibir(
            q,
            [
                {"elemento": cable["id"], "resultado": "RECIBIDO"},
                {"elemento": tubo["id"], "resultado": "NOVEDAD", "novedad": "x", "recibido": "1.5"},
            ],
        )
        self.assertIn("sin decimales", str(decimal_mal.json()))
        falta, _ = self.recibir(q, [{"elemento": cable["id"], "resultado": "RECIBIDO"}])
        self.assertIn("Falta decir cómo llegó: ", str(falta.json()))
        ok, _ = self.recibir(
            q,
            [
                {"elemento": cable["id"], "resultado": "NOVEDAD", "novedad": "Llegó cortado", "recibido": "4.75"},
                {"elemento": tubo["id"], "resultado": "RECIBIDO"},
            ],
        )
        self.assertEqual(ok.status_code, 201, ok.content)
        rem = Remision.objects.get(pk=d["id"])
        self.assertEqual(rem.estado, "RECIBIDA_NOVEDADES")
        self.assertEqual(
            Registro.objects.get(objeto_id=d["id"], accion="RECIBIR").cambios["novedades"],
            ["100: llegó 4.75 · Llegó cortado"],
        )

    def test_la_primera_firma_gana(self):
        _, d = self.despachada()
        q = self.escanear(d).json()
        self.assertEqual(self.recibir(q)[0].status_code, 201)
        r, _ = self.recibir(q, u=self.op)
        self.assertEqual((r.status_code, r.json()["codigo"]), (409, "ya_recibida"))
        self.assertIn("Ana Ruiz", r.json()["detail"])
        # AUD-64: con la hora de Colombia, no la de la base (UTC). A las 8 p. m. allá ya es otro día
        Recepcion.objects.update(recibida_en=datetime(2030, 1, 7, 1, 30, tzinfo=UTC))
        r, _ = self.recibir(q, u=self.op)
        self.assertEqual(r.json()["detail"], "Ya la recibió Ana Ruiz el 06/01/2030 a las 20:30.")
        self.assertEqual(self.escanear(d, u=self.op).json()["recepcion"]["receptor_nombre"], "Ana Ruiz")

    def test_reglas_de_quien_y_cuando(self):
        s, d = self.despachada()
        q = self.escanear(d).json()
        self.assertEqual(self.recibir(q, u=self.alm)[0].status_code, 403)  # solo Operativo/Ingeniería (Q5)
        self.assertEqual(self.recibir(q, firma="data:image/png;base64,AAAA")[0].status_code, 400)
        # Sin sesión: nada
        rem = Remision.objects.get(pk=d["id"])
        anon = APIClient().get(f"/api/recepciones/remision/{token_qr(rem)}/")
        self.assertIn(anon.status_code, (401, 403))
        self.assertNotIn(d["numero_texto"], anon.content.decode())
        self.assertEqual(self.como(self.op2).get("/api/recepciones/remision/inventado:xx/").status_code, 404)
        # Generada (sin despachar) o anulada: no se recibe
        g = self.remision(self.autorizada(), [{"material": self.cable.id, "cantidad": "1"}])
        q2 = self.escanear(g).json()
        self.assertEqual(self.recibir(q2)[0].json()["codigo"], "estado")
        self.como(self.alm).post(
            f"/api/despachos/{g['id']}/anular/", {"version": g["version"], "motivo": "x"}, format="json"
        )
        self.assertEqual(self.recibir(q2)[0].json()["codigo"], "anulada")

    def test_pendiente_de_entrega_que_aparece_se_recibe(self):
        _, d = self.despachada()
        self.como(self.alm).post(
            f"/api/despachos/{d['id']}/no-entregada/", {"version": d["version"], "motivo": "Varada"}, format="json"
        )
        self.assertEqual(self.recibir(self.escanear(d).json())[0].status_code, 201)

    def test_firmada_sobre_una_version_vieja_se_acepta_y_queda_marcada(self):
        _, d = self.despachada()
        vieja = self.escanear(d).json()  # descargada en el celular antes de la modificación
        self.como(self.alm).post(
            f"/api/despachos/{d['id']}/modificar/",
            {
                "version": d["version"],
                "motivo": "Sale menos cable",
                "elementos": [
                    {"material": self.cable.id, "cantidad": "5"},
                    {"material": self.tubo.id, "cantidad": "2"},
                ],
            },
            format="json",
        )
        r, _ = self.recibir(vieja)
        self.assertEqual(r.status_code, 201, r.content)
        rec = Recepcion.objects.get(remision_id=d["id"])
        self.assertTrue(rec.version_desactualizada)
        self.assertEqual(rec.version.numero, 1)

    def test_desde_la_cola_no_se_repite(self):
        _, d = self.despachada()
        q = self.escanear(d).json()
        clave = {"HTTP_IDEMPOTENCY_KEY": str(uuid.uuid4())}
        r1, cuerpo = self.recibir(q, cabeceras=clave)
        r2 = self.como(self.op2).post("/api/recepciones/", cuerpo, format="json", **clave)
        self.assertEqual((r1.status_code, r2.status_code), (201, 201))
        self.assertEqual(r2["Idempotent-Replayed"], "true")
        self.assertEqual(Recepcion.objects.count(), 1)

    def test_si_se_corta_antes_de_guardar_la_clave_el_reenvio_la_recibe(self):
        """AUD-63: la recepción y su clave se guardan juntas o no se guarda ninguna."""
        _, d = self.despachada()
        q = self.escanear(d).json()
        clave = {"HTTP_IDEMPOTENCY_KEY": str(uuid.uuid4())}
        with mock.patch.object(AccionSincronizada.objects, "create", side_effect=OperationalError("se cortó")):
            with self.assertRaises(OperationalError):
                self.recibir(q, cabeceras=clave)
        res, _ = self.recibir(q, cabeceras=clave)
        self.assertEqual(res.status_code, 201, res.content)  # antes: 409 «Ya la recibió Ana Ruiz»
        self.assertEqual(Recepcion.objects.count(), 1)

    def test_paquete_sin_senal_trae_las_que_estan_en_camino(self):
        _, d = self.despachada()
        g = self.remision(self.autorizada(), [{"material": self.cable.id, "cantidad": "1"}])  # sin despachar
        paq = self.como(self.op2).get("/api/sincronizacion/paquete/").json()["remisiones"]
        self.assertEqual([r["id"] for r in paq], [d["id"]])
        self.assertNotIn(g["id"], [r["id"] for r in paq])
        self.assertEqual(self.como(self.alm).get("/api/sincronizacion/paquete/").json()["remisiones"], [])
        self.recibir(paq[0])
        self.assertEqual(self.como(self.op2).get("/api/sincronizacion/paquete/").json()["remisiones"], [])

    def test_archivar_el_proyecto_no_quita_del_celular_lo_que_va_en_camino(self):
        # AUD-108: la remisión se podía recibir con señal, pero el celular dejaba de descargarla
        _, d = self.despachada()
        rem = Remision.objects.select_related("proyecto").get(pk=d["id"])
        rem.proyecto.archivado = True
        rem.proyecto.save()
        paq = self.como(self.op2).get("/api/sincronizacion/paquete/").json()
        self.assertEqual([(r["id"], r["proyecto_nombre"]) for r in paq["remisiones"]], [(d["id"], rem.proyecto.nombre)])
        self.assertNotIn(rem.proyecto_id, [p["id"] for p in paq["proyectos"]])  # para pedir, sigue sin salir
        self.assertEqual(self.recibir(paq["remisiones"][0])[0].status_code, 201)

    def test_el_paquete_no_consulta_mas_con_mas_remisiones(self):
        # AUD-73: hacía seis consultas por cada remisión en camino, y lo bajan todos los operativos en cada cambio
        self.despachada()
        c = self.como(self.op2)
        with CaptureQueriesContext(connection) as una:
            c.get("/api/sincronizacion/paquete/")
        for _ in range(3):
            self.despachada()
        with CaptureQueriesContext(connection) as cuatro:
            filas = c.get("/api/sincronizacion/paquete/").json()["remisiones"]
        self.assertEqual((len(filas), len(cuatro)), (4, len(una)))

    def test_documentos_llevan_la_recepcion(self):
        _, d = self.despachada()
        q = self.escanear(d).json()
        cable, tubo = q["elementos"]
        self.recibir(
            q,
            [
                {"elemento": cable["id"], "resultado": "NOVEDAD", "novedad": "Cortado", "recibido": "4"},
                {"elemento": tubo["id"], "resultado": "RECIBIDO"},
            ],
        )
        from io import BytesIO

        from openpyxl import load_workbook

        x = self.como(self.alm).get(f"/api/despachos/{d['id']}/excel/")
        wb = load_workbook(BytesIO(x.content))
        filas = list(wb["Elementos"].iter_rows(values_only=True))
        self.assertEqual([f[5] for f in filas[1:]], [4, 2])  # columna R
        datos = dict(wb["Remision"].iter_rows(min_row=2, values_only=True))
        self.assertTrue(datos["Recibido por"].startswith("Ana Ruiz"))
        self.assertEqual(self.como(self.alm).get(f"/api/despachos/{d['id']}/pdf/").status_code, 200)


@override_settings(MEDIA_ROOT=MEDIA)
class ALaVezTests(Base, TransactionTestCase):
    def test_dos_firman_a_la_vez_gana_una(self):
        _, d = self.despachada()
        q = self.escanear(d).json()
        antes = ImagenFirma.objects.count()  # la de la autorización
        codigos = en_hilos(lambda: self.recibir(q)[0].status_code, lambda: self.recibir(q, u=self.op)[0].status_code)
        self.assertEqual(sorted(codigos), [201, 409])
        self.assertEqual(Recepcion.objects.count(), 1)
        # La imagen de la que perdió no queda guardada (#156): va en el mismo punto de guardado que la recepción
        self.assertEqual(ImagenFirma.objects.count(), antes + 1)
        self.assertEqual(Recepcion.objects.get().imagen_firma, ImagenFirma.objects.latest("pk"))

    def test_el_celular_reenvia_mientras_la_primera_se_procesa(self):
        """AUD-63: la copia que llega mientras la primera termina no se rechaza; el siguiente intento recibe el 201."""
        _, d = self.despachada()
        q = self.escanear(d).json()
        clave = {"HTTP_IDEMPOTENCY_KEY": str(uuid.uuid4())}
        _, cuerpo = self.recibir({**q, "id": str(uuid.uuid4())})  # no existe esa remisión: solo arma el cuerpo
        cuerpo["remision"] = q["id"]
        dentro = threading.Event()
        armar, guardar_clave = documentos.guardar, AccionSincronizada.objects.create

        def lento(rec):
            dentro.set()  # la primera ya tiene la remisión; ahora sale la segunda copia
            for _ in range(200):  # y no sigue hasta que la segunda quede esperándola, tarde lo que tarde
                with connection.cursor() as c:
                    c.execute(
                        "SELECT count(*) FROM pg_stat_activity"
                        " WHERE datname = current_database() AND wait_event_type = 'Lock'"
                    )
                    if c.fetchone()[0]:
                        break
                time.sleep(0.05)
            return armar(rec)

        def clave_lenta(**campos):
            if campos["estado_http"] == 201:
                time.sleep(0.5)
            return guardar_clave(**campos)

        def enviar(esperar=False):
            if esperar:
                dentro.wait(10)
            return self.como(self.op2).post("/api/recepciones/", cuerpo, format="json", **clave)

        with (
            mock.patch("recepcion.servicios.documentos.guardar", side_effect=lento),
            mock.patch.object(AccionSincronizada.objects, "create", side_effect=clave_lenta),
        ):
            r1, r2 = en_hilos(enviar, lambda: enviar(esperar=True))
        self.assertEqual(r1.status_code, 201, r1.content)
        self.assertEqual((r2.status_code, r2.json()["codigo"]), (409, "en_proceso"))  # la cola lo reintenta sola
        r3 = enviar()
        self.assertEqual((r3.status_code, r3["Idempotent-Replayed"]), (201, "true"))
        self.assertEqual(Recepcion.objects.count(), 1)
