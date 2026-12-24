"""AUD-71: con muchas personas a la vez, la app espera su turno en vez de agotar las conexiones de PostgreSQL."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

from django.conf import settings
from django.db import connection
from django.test import TestCase

# Diez hilos a la vez, como diez peticiones: cada uno mira cuántas conexiones tiene abiertas la app
CODIGO = """
import json, django, threading
django.setup()
from django.db import connection
vistas, fallas = [], []
def peticion():
    try:
        with connection.cursor() as c:
            c.execute("SELECT count(*), pg_sleep(0.2) FROM pg_stat_activity WHERE application_name = 'scm-prueba-pool'")
            vistas.append(c.fetchone()[0])
    except Exception as e:
        fallas.append(repr(e))
    finally:
        connection.close()
hilos = [threading.Thread(target=peticion) for _ in range(10)]
[h.start() for h in hilos]; [h.join() for h in hilos]
print(json.dumps({"maximo": max(vistas, default=0), "atendidas": len(vistas), "fallas": fallas}))
"""


class ConexionesTests(TestCase):  # con base: las SimpleTestCase no la crean
    def test_diez_peticiones_a_la_vez_caben_en_dos_conexiones(self):
        bd = connection.settings_dict  # la base de pruebas: la de DATABASE_URL puede no existir
        propias = ("DJANGO_", "SCM_", "ILUX_", "DATABASE_")
        entorno = {k: v for k, v in os.environ.items() if not k.startswith(propias)} | {
            "DJANGO_SETTINGS_MODULE": "config.settings.prod",
            "DJANGO_SECRET_KEY": "solo-para-la-prueba",
            "DJANGO_ALLOWED_HOSTS": "scm.ejemplo.com",
            "DATABASE_URL": "postgres://{USER}:{PASSWORD}@{HOST}:{PORT}/{NAME}".format(**bd),
            "PGAPPNAME": "scm-prueba-pool",
            "SCM_BD_CONEXIONES": "2",
        }
        r = subprocess.run(  # noqa: S603
            [sys.executable, "-c", CODIGO],
            cwd=settings.BASE_DIR,
            env=entorno,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        d = json.loads(r.stdout.splitlines()[-1])
        self.assertEqual((d["atendidas"], d["fallas"]), (10, []))
        self.assertLessEqual(d["maximo"], 2)

    def test_la_version_vieja_y_la_nueva_caben_juntas_en_el_plan_mas_pequeno(self):
        """22 conexiones en el PostgreSQL de 1 GiB. Al actualizar, las dos versiones corren a la vez por un momento."""
        raiz = Path(settings.BASE_DIR).parent
        procesos = int(re.search(r'"--workers", "(\d+)"', (raiz / "Dockerfile").read_text(encoding="utf-8"))[1])
        prod = (raiz / "backend/config/settings/prod.py").read_text(encoding="utf-8")
        por_proceso = int(re.search(r'"SCM_BD_CONEXIONES", "(\d+)"', prod)[1])
        self.assertLessEqual(2 * procesos * por_proceso, 22)
