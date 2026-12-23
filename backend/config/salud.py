"""Chequeos de salud (#61, #9, AUD-67). Son dos porque los leen dos que hacen cosas distintas:

- `/api/salud/`: el monitoreo externo. Responde 200 solo si la base y la caché responden, y avisa si falla cualquiera.
- `/api/salud/app/`: la plataforma, que deja de mandarle personas a la app si no responde 200. Por eso solo exige la
  base: sin Valkey la app sigue funcionando (config/cache_tolerante.py).
"""

from django.core.cache import cache
from django.db import connection
from django.http import JsonResponse

RUTA_PLATAFORMA = "/api/salud/app/"


def _base():
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return True
    except Exception:  # noqa: BLE001 - el chequeo informa, no revienta
        return False


def _cache():
    try:
        cache.set("salud", "ok", 10)
        return cache.get("salud") == "ok"
    except Exception:  # noqa: BLE001
        return False


def salud(request):
    estado = {"base_de_datos": _base(), "cache": _cache()}
    ok = all(estado.values())
    return JsonResponse({"ok": ok, **estado}, status=200 if ok else 503)


class SaludParaLaPlataforma:
    """Va de primera en MIDDLEWARE. El chequeo entra por la IP interna del contenedor, no por el dominio, y Django
    respondería 400 al revisar el nombre del servidor. Solo esta ruta se salta esa revisión, y no dice nada más que
    sí o no."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path != RUTA_PLATAFORMA:
            return self.get_response(request)
        ok = _base()
        return JsonResponse({"ok": ok}, status=200 if ok else 503)
