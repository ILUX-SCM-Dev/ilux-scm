"""Autenticación de la API con la sesión de Django (cookie HttpOnly), decisión D26."""

from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import PermissionDenied

from .models import Ficha

# Con clave temporal solo se puede usar esto hasta cambiarla (#20)
RUTAS_CON_CLAVE_TEMPORAL = ("/api/auth/",)


class SesionConCookie(SessionAuthentication):
    """Igual que SessionAuthentication (exige CSRF en lo que cambia datos), pero sin sesión responde 401 y no 403.

    DRF solo responde 401 si la autenticación declara una cabecera WWW-Authenticate. La PWA usa ese 401 para
    saber que la sesión venció y pedir el inicio de sesión de nuevo.
    """

    def authenticate_header(self, request):
        return 'Session realm="api"'

    def authenticate(self, request):
        resultado = super().authenticate(request)
        if resultado is not None and not request.path.startswith(RUTAS_CON_CLAVE_TEMPORAL):
            if Ficha.objects.filter(usuario=resultado[0], debe_cambiar_clave=True).exists():
                raise PermissionDenied(
                    {"detail": "Debes cambiar tu contraseña temporal antes de seguir.", "codigo": "cambiar_clave"}
                )
        return resultado
