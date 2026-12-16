"""La caché tolerante (auditoría 2): con Valkey caído la API sigue respondiendo y el fallo queda en el log."""

from django.test import SimpleTestCase, TestCase, override_settings
from rest_framework.test import APIClient

from cuentas.permisos import OPERATIVO
from cuentas.pruebas import usuario

# Un puerto donde no hay nada: simula Valkey caído sin tocar el de verdad
CAIDA = {
    "default": {
        "BACKEND": "config.cache_tolerante.CacheTolerante",
        "LOCATION": "redis://127.0.0.1:1/0",
        "OPTIONS": {"socket_connect_timeout": 0.2, "socket_timeout": 0.2},
    }
}


@override_settings(CACHES=CAIDA)
class ValkeyCaidoTests(TestCase):
    def setUp(self):
        from config import cache_tolerante

        cache_tolerante._ultimo_aviso = None  # cada prueba ve su propio aviso en el log

    def test_la_api_responde_con_valkey_caido_y_lo_registra(self):
        self.assertLess(APIClient().get("/api/auth/csrf/").status_code, 300)
        op = usuario("op", OPERATIVO, password="Clave-Buena-2026")
        # El inicio de sesión usa la caché (bloqueo por intentos): con Valkey caído entra igual y queda en el log
        with self.assertLogs("scm.cache", level="ERROR"):
            r = self.client.post(
                "/api/auth/login/", {"username": "op", "password": "Clave-Buena-2026"}, content_type="application/json"
            )
        self.assertEqual(r.status_code, 200, r.content)
        c = APIClient()
        c.force_authenticate(op)
        self.assertEqual(c.get("/api/solicitudes/").status_code, 200)

    def test_get_devuelve_el_valor_por_defecto(self):
        from django.core.cache import cache

        with self.assertLogs("scm.cache", level="ERROR"):
            self.assertEqual(cache.get("x", []), [])
        self.assertIsNone(cache.get("x"))
        self.assertFalse(cache.add("x", 1))
        self.assertIsNone(cache.set("x", 1))


class SinValkeyTests(SimpleTestCase):
    def test_con_valkey_real_funciona_como_cache_normal(self):
        import os

        from config.cache_tolerante import CacheTolerante

        url = os.environ.get("VALKEY_URL_PRUEBAS", "redis://127.0.0.1:6379/15")
        c = CacheTolerante(url, {})
        try:
            c.set("scm-prueba", "ok", 5)
        except Exception:  # noqa: BLE001
            self.skipTest("Sin Valkey local")
        if c.get("scm-prueba") is None:
            self.skipTest("Sin Valkey local")
        self.assertEqual(c.get("scm-prueba"), "ok")
        c.delete("scm-prueba")
