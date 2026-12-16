"""Caché en Valkey que no tumba la API si Valkey se cae (auditoría 2, AUD-14).

La usan el límite de peticiones (DRF) y el bloqueo por intentos fallidos. Con la caché de Django normal, si Valkey
no responde TODA petición da 500 (incluso /api/auth/csrf/), aunque PostgreSQL —la fuente de verdad— esté bien.
Aquí, un fallo de conexión se registra en `scm.cache` y la operación sigue como si la clave no existiera:

- Límite de peticiones y bloqueo por intentos: quedan sin efecto mientras Valkey esté caído (se degrada la
  protección, no el servicio). Argon2 sigue haciendo lento cada intento de clave. Decisión a validar por el equipo.
- Con tiempos de conexión cortos (OPTIONS en settings) una caída no vuelve lenta cada petición.
"""

import logging
import time

from django.core.cache.backends.redis import RedisCache

log = logging.getLogger("scm.cache")
_ultimo_aviso = None


def _registrar(operacion, exc):
    # Un mensaje por minuto como máximo: si Valkey se cae, no se llena el log con una línea por petición
    global _ultimo_aviso
    ahora = time.monotonic()
    if _ultimo_aviso is None or ahora - _ultimo_aviso > 60:
        _ultimo_aviso = ahora
        log.error("Valkey no responde (%s): la caché queda sin efecto mientras tanto. %s", operacion, exc)


def _tolerante(nombre, por_defecto):
    def metodo(self, *args, **kwargs):
        try:
            return getattr(super(CacheTolerante, self), nombre)(*args, **kwargs)
        except Exception as exc:  # noqa: BLE001 redis.ConnectionError, TimeoutError, etc.
            _registrar(nombre, exc)
            if nombre == "get" and len(args) > 1:
                return args[1]  # el valor por defecto que pidió quien llama
            if nombre == "get" and "default" in kwargs:
                return kwargs["default"]
            return por_defecto

    metodo.__name__ = nombre
    return metodo


class CacheTolerante(RedisCache):
    get = _tolerante("get", None)
    set = _tolerante("set", None)
    add = _tolerante("add", False)
    delete = _tolerante("delete", False)
    touch = _tolerante("touch", False)
    has_key = _tolerante("has_key", False)
    get_many = _tolerante("get_many", {})
    set_many = _tolerante("set_many", [])
    delete_many = _tolerante("delete_many", None)
    incr = _tolerante("incr", 0)
    clear = _tolerante("clear", None)
