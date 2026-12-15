"""Producción (y la demo con túnel). Lo sensible no tiene valor por defecto: si falta, la app no arranca.

Variables: DJANGO_SECRET_KEY, DATABASE_URL, DJANGO_ALLOWED_HOSTS, DJANGO_CSRF_TRUSTED_ORIGINS y, en producción,
VALKEY_URL. Opcionales: ILUX_SESION_HORAS, ILUX_HSTS_SEGUNDOS, ILUX_URL_PUBLICA, ILUX_REDIRIGIR_HTTPS.
"""

import os

os.environ["DJANGO_DEBUG"] = "0"  # en producción nunca hay modo depuración
os.environ.setdefault("ILUX_DETRAS_DE_PROXY", "1")  # App Platform y el túnel terminan el HTTPS

from .base import *  # noqa: E402,F403
from .base import env  # noqa: E402

ALLOWED_HOSTS = env("DJANGO_ALLOWED_HOSTS").split(",")
