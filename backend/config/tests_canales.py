"""#255 (AUD-80): un canal de avisos sin mensajes no se cae."""

import os
import subprocess
import sys

from django.conf import settings
from django.test import SimpleTestCase

CODIGO = """
import asyncio
from channels.layers import get_channel_layer
async def ver():
    canales = get_channel_layer()
    conexion = canales.connection(0).connection_pool.make_connection()
    print(canales.brpop_timeout, conexion.socket_timeout)
asyncio.run(ver())
"""


class CanalesTests(SimpleTestCase):
    def test_la_conexion_espera_mas_que_el_canal(self):
        # Sin Valkey de por medio: basta mirar los dos tiempos. Si empatan, el canal quieto se cae cada tanto
        entorno = os.environ | {"DJANGO_SETTINGS_MODULE": "config.settings.dev", "VALKEY_URL": "redis://127.0.0.1:1/0"}
        r = subprocess.run(  # noqa: S603
            [sys.executable, "-c", CODIGO],
            cwd=settings.BASE_DIR,
            env=entorno,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        canal, conexion = map(float, r.stdout.split())
        self.assertGreater(conexion, canal)
