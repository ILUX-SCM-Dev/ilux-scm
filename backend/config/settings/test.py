"""Pruebas: misma base que desarrollo (PostgreSQL de Docker Compose o del CI)."""

from .dev import *  # noqa: F403

# Caché en memoria: cada corrida empieza limpia y no depende de que Valkey esté arriba
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
CHANNEL_LAYERS = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}

# Las pruebas hacen cientos de peticiones seguidas desde la misma IP: ahí el límite no aplica
# (las pruebas del límite lo fijan ellas mismas)
REST_FRAMEWORK = {
    **REST_FRAMEWORK,  # noqa: F405
    "DEFAULT_THROTTLE_RATES": {"anon": None, "user": None, "login": None, "publica": None},
}
