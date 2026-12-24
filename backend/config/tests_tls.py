"""#193 (D26): con el certificado de la autoridad se comprueba que el servidor de PostgreSQL sea el correcto."""

import json
import os
import subprocess
import sys

from django.conf import settings
from django.test import SimpleTestCase

PEM = "-----BEGIN CERTIFICATE-----\nMIIBprueba\n-----END CERTIFICATE-----"
CODIGO = """
import json
from django.conf import settings
o = settings.DATABASES["default"].get("OPTIONS", {})
ca = o.get("sslrootcert")
print(json.dumps([o.get("sslmode"), open(ca).read().strip() if ca else None]))
"""


def configuracion(url="postgres://u:c@db.ejemplo.com:25060/scm?sslmode=require", **entorno):
    """Arranca Django aparte con la configuración de producción y dice cómo se va a conectar."""
    variables = {k: v for k, v in os.environ.items() if k != "DATABASE_CA_CERT"} | {
        "DJANGO_SETTINGS_MODULE": "config.settings.prod",
        "DJANGO_SECRET_KEY": "solo-para-la-prueba",
        "DJANGO_ALLOWED_HOSTS": "scm.ejemplo.com",
        "DATABASE_URL": url,
        **entorno,
    }
    return subprocess.run(  # noqa: S603
        [sys.executable, "-c", CODIGO], cwd=settings.BASE_DIR, env=variables, capture_output=True, text=True, timeout=60
    )


class CertificadoDePostgresqlTests(SimpleTestCase):
    def test_con_el_certificado_se_verifica_el_servidor(self):
        self.assertEqual(json.loads(configuracion(DATABASE_CA_CERT=PEM).stdout), ["verify-full", PEM])

    def test_sin_el_certificado_todo_sigue_como_lo_dice_la_url(self):
        self.assertEqual(json.loads(configuracion().stdout), ["require", None])
        self.assertEqual(json.loads(configuracion("postgres://u:c@localhost/scm").stdout), [None, None])

    def test_la_url_puede_pedir_que_no_se_compruebe_el_nombre(self):
        r = configuracion("postgres://u:c@db/scm?sslmode=verify-ca", DATABASE_CA_CERT=PEM)
        self.assertEqual(json.loads(r.stdout)[0], "verify-ca")

    def test_un_certificado_que_no_lo_es_no_deja_arrancar(self):
        r = configuracion(DATABASE_CA_CERT="/ruta/al/archivo.crt")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("DATABASE_CA_CERT no es un certificado PEM", r.stderr)
