"""Consecutivos de solicitud y de remisión (#22)."""

import threading
from datetime import datetime
from unittest import skipUnless
from zoneinfo import ZoneInfo

from django.db import connection, transaction
from django.test import TestCase, TransactionTestCase
from rest_framework.test import APIClient

from auditoria.models import Registro
from cuentas.permisos import ADMIN, ALMACEN, LIDER
from cuentas.pruebas import usuario

from .consecutivos import formato_remision, formato_solicitud, siguiente_remision, siguiente_solicitud
from .models import Consecutivo, Empresa

BOGOTA = ZoneInfo("America/Bogota")


class SeriesTests(TestCase):
    def test_remision_consecutiva_y_con_los_digitos_configurados(self):
        with transaction.atomic():
            a, b = siguiente_remision(), siguiente_remision()
        self.assertEqual(b, a + 1)
        self.assertEqual(formato_remision(7), "0007")
        e = Empresa.actual()
        e.digitos_remision = 6
        e.save()
        self.assertEqual(formato_remision(7), "000007")

    def test_solicitud_reinicia_cada_anio_por_defecto(self):
        with transaction.atomic():
            self.assertEqual(siguiente_solicitud(datetime(2027, 12, 31, 20, tzinfo=BOGOTA)), (2027, 1))
            self.assertEqual(siguiente_solicitud(datetime(2027, 12, 31, 21, tzinfo=BOGOTA)), (2027, 2))
            self.assertEqual(siguiente_solicitud(datetime(2028, 1, 1, 8, tzinfo=BOGOTA)), (2028, 1))
        self.assertEqual(formato_solicitud(2027, 1), "SOL-2027-0001")

    def test_el_anio_es_el_de_colombia(self):
        # 31 dic a las 11 p. m. en Bogotá ya es 1 de enero en UTC: cuenta como 2027
        with transaction.atomic():
            anio, _ = siguiente_solicitud(datetime(2027, 12, 31, 23, tzinfo=BOGOTA))
        self.assertEqual(anio, 2027)

    def test_serie_continua_si_la_empresa_no_reinicia(self):
        e = Empresa.actual()
        e.solicitud_reinicia_anual = False
        e.prefijo_solicitud = "REQ"
        e.save()
        with transaction.atomic():
            self.assertEqual(siguiente_solicitud(datetime(2027, 6, 1, tzinfo=BOGOTA)), (0, 1))
            self.assertEqual(siguiente_solicitud(datetime(2028, 6, 1, tzinfo=BOGOTA)), (0, 2))
        self.assertEqual(formato_solicitud(0, 2), "REQ-00002")

    def test_si_la_transaccion_falla_el_numero_no_se_gasta(self):
        try:
            with transaction.atomic():
                siguiente_remision()
                raise ValueError
        except ValueError:
            pass
        with transaction.atomic():
            self.assertEqual(siguiente_remision(), 1)


class FijarTests(TestCase):
    def setUp(self):
        self.c = APIClient()
        self.c.force_authenticate(usuario("adm", ADMIN))

    def test_el_admin_fija_la_remision_inicial_y_queda_en_la_bitacora(self):
        r = self.c.post("/api/consecutivos/", {"tipo": "REMISION", "siguiente": 5121}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["remision"], {"siguiente": 5121, "texto": "5121"})
        with transaction.atomic():
            self.assertEqual(siguiente_remision(), 5121)
        reg = Registro.objects.get(accion=Registro.Accion.CONFIGURAR)
        self.assertEqual(reg.cambios, {"siguiente": [1, 5121]})

    def test_solo_hacia_adelante(self):
        self.c.post("/api/consecutivos/", {"tipo": "REMISION", "siguiente": 5121}, format="json")
        for n in (5121, 5000, 1, "abc"):  # 5121 ya es el próximo: no es avanzar
            with self.subTest(n=n):
                r = self.c.post("/api/consecutivos/", {"tipo": "REMISION", "siguiente": n}, format="json")
                self.assertEqual(r.status_code, 400)
        self.assertEqual(Consecutivo.objects.get(tipo="REMISION").ultimo, 5120)

    def test_solo_el_administrador(self):
        for perfil in (LIDER, ALMACEN):
            c = APIClient()
            c.force_authenticate(usuario(f"u-{perfil}", perfil))
            with self.subTest(perfil=perfil):
                self.assertEqual(c.get("/api/consecutivos/").status_code, 403)
                r = c.post("/api/consecutivos/", {"tipo": "REMISION", "siguiente": 9000}, format="json")
                self.assertEqual(r.status_code, 403)

    def test_estado_muestra_los_proximos(self):
        d = self.c.get("/api/consecutivos/").json()
        self.assertEqual(d["remision"]["texto"], "0001")
        self.assertRegex(d["solicitud"]["texto"], r"^SOL-\d{4}-0001$")


class FueraDeTransaccionTests(TransactionTestCase):
    def test_fuera_de_una_transaccion_es_un_error(self):
        with self.assertRaises(RuntimeError):
            siguiente_remision()


@skipUnless(connection.vendor == "postgresql", "el bloqueo de fila se prueba en PostgreSQL")
class ConcurrenciaTests(TransactionTestCase):
    """Varias personas generan al mismo tiempo: ningún número se repite ni se salta (#22)."""

    HILOS = 8
    POR_HILO = 5

    def test_sin_duplicados_con_hilos_en_paralelo(self):
        numeros, errores = [], []
        barrera = threading.Barrier(self.HILOS)

        def trabajar():
            try:
                barrera.wait()
                for _ in range(self.POR_HILO):
                    with transaction.atomic():
                        numeros.append(siguiente_remision())
            except Exception as e:  # noqa: BLE001
                errores.append(e)
            finally:
                connection.close()

        hilos = [threading.Thread(target=trabajar) for _ in range(self.HILOS)]
        for h in hilos:
            h.start()
        for h in hilos:
            h.join()
        self.assertEqual(errores, [])
        total = self.HILOS * self.POR_HILO
        self.assertEqual(sorted(numeros), list(range(1, total + 1)))
