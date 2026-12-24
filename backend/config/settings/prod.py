"""Producción (y la demo con túnel). Lo sensible no tiene valor por defecto: si falta, la app no arranca.

Variables: DJANGO_SECRET_KEY, DATABASE_URL, DJANGO_ALLOWED_HOSTS, DJANGO_CSRF_TRUSTED_ORIGINS y, en producción,
VALKEY_URL. Opcionales: DATABASE_CA_CERT (certificado PEM: verifica el servidor de PostgreSQL), SCM_HSTS_SEGUNDOS,
SCM_CABECERA_IP (cabecera del proveedor con la IP del cliente), SCM_URL_PUBLICA, SCM_REDIRIGIR_HTTPS,
SCM_BD_CONEXIONES (conexiones a PostgreSQL por proceso).
"""

import os

os.environ["DJANGO_DEBUG"] = "0"  # en producción nunca hay modo depuración
os.environ.setdefault("SCM_DETRAS_DE_PROXY", "1")  # App Platform y el túnel terminan el HTTPS

from .base import *  # noqa: E402,F403
from .base import DATABASES, env  # noqa: E402

ALLOWED_HOSTS = env("DJANGO_ALLOWED_HOSTS").split(",")

# Pool de conexiones (ADR 0002, AUD-71). El PostgreSQL de 1 GiB deja usar 22: sin tope, con varias personas a la vez se
# acababan y la app respondía 500. Lo que no cabe espera su turno. Este número es POR PROCESO y la imagen arranca 2:
# 2 × 5 = 10. Al actualizar, la versión nueva enciende antes de que se apague la vieja: 20. No subirlo sin mirar el
# plan contratado.
if DATABASES["default"]["ENGINE"].endswith("postgresql"):  # la imagen se construye sin base
    DATABASES["default"].setdefault("OPTIONS", {})["pool"] = {
        "min_size": 1,
        "max_size": int(os.environ.get("SCM_BD_CONEXIONES", "5")),
        "timeout": 20,  # segundos esperando turno; el celular espera 30
    }
    DATABASES["default"]["CONN_HEALTH_CHECKS"] = True  # si el proveedor reinicia la base, no se reutiliza una caída
