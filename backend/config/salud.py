"""Chequeo de salud para el monitoreo y el balanceador (#61, #9): responde 200 solo si la base y la caché responden."""

from django.core.cache import cache
from django.db import connection
from django.http import JsonResponse


def salud(request):
    estado = {"base_de_datos": False, "cache": False}
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        estado["base_de_datos"] = True
    except Exception:  # noqa: BLE001 - el chequeo informa, no revienta
        pass
    try:
        cache.set("salud", "ok", 10)
        estado["cache"] = cache.get("salud") == "ok"
    except Exception:  # noqa: BLE001
        pass
    ok = all(estado.values())
    return JsonResponse({"ok": ok, **estado}, status=200 if ok else 503)
