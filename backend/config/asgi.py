"""Punto de entrada ASGI (D23, #61): una sola app sirve la API REST, los WebSockets, los estáticos y la PWA.

En desarrollo lo usa runserver (daphne en INSTALLED_APPS); en producción, Uvicorn (ver Dockerfile).
"""

import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")
django_asgi_app = get_asgi_application()  # primero Django; después lo que importa modelos

from channels.auth import AuthMiddlewareStack  # noqa: E402
from channels.routing import ProtocolTypeRouter, URLRouter  # noqa: E402
from channels.security.websocket import AllowedHostsOriginValidator  # noqa: E402

from notificaciones.routing import websocket_urlpatterns  # noqa: E402


def app_websocket():
    """Sesión: la misma cookie de la API. Origen: solo los dominios de ALLOWED_HOSTS (se leen al crearla)."""
    return AllowedHostsOriginValidator(AuthMiddlewareStack(URLRouter(websocket_urlpatterns)))


application = ProtocolTypeRouter({"http": django_asgi_app, "websocket": app_websocket()})
