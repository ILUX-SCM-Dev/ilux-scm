"""AUD-70: un error 500 en producción deja su traza en la consola, que es lo que recoge el proveedor."""

import os
import subprocess
import sys

from django.conf import settings
from django.test import SimpleTestCase

CODIGO = """
import django
django.setup()
from django.test import Client
c = Client(raise_request_exception=False, HTTP_HOST="scm.ejemplo.com")
print(c.get("/api/configuracion/publica/", secure=True).status_code)
"""


class RegistroEnProduccionTests(SimpleTestCase):
    def test_un_error_500_deja_su_traza(self):
        # Una base que no existe: cualquier consulta falla
        entorno = {k: v for k, v in os.environ.items() if k != "VALKEY_URL"} | {
            "DJANGO_SETTINGS_MODULE": "config.settings.prod",
            "DJANGO_SECRET_KEY": "solo-para-la-prueba",
            "DJANGO_ALLOWED_HOSTS": "scm.ejemplo.com",
            "DATABASE_URL": "postgres://u:c@127.0.0.1:1/no_existe",
        }
        orden = [sys.executable, "-c", CODIGO]
        r = subprocess.run(  # noqa: S603
            orden, cwd=settings.BASE_DIR, env=entorno, capture_output=True, text=True, encoding="utf-8", timeout=60
        )
        self.assertEqual(r.stdout.strip(), "500", r.stderr[-500:])
        self.assertIn("ERROR django.request: Internal Server Error: /api/configuracion/publica/", r.stderr)
        self.assertIn("Traceback", r.stderr)
        self.assertIn("OperationalError", r.stderr)
