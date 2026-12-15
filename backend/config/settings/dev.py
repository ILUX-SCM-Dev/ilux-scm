"""Desarrollo: PostgreSQL y Valkey de Docker Compose (docker compose up -d desde la raíz del repo)."""

import os

os.environ.setdefault("DJANGO_DEBUG", "1")
os.environ.setdefault("DJANGO_SECRET_KEY", "solo-para-desarrollo-no-usar-en-produccion")
os.environ.setdefault("DATABASE_URL", "postgres://scm:scm_local@localhost:5432/scm")
os.environ.setdefault("VALKEY_URL", "redis://localhost:6379/0")

from .base import *  # noqa: E402

# Cualquier host, para probar desde el celular en la misma red
ALLOWED_HOSTS = ["*"]
