"""De qué dirección viene una petición (AUD-61). La bitácora y el límite de peticiones usan la misma respuesta.

`X-Forwarded-For` no sirve: el primer valor lo escribe quien hace la petición. Detrás de un proveedor se usa la cabecera
que pone él mismo y que reemplaza lo que haya mandado el cliente (SCM_CABECERA_IP; en App Platform,
`do-connecting-ip`). Sin esa variable, la dirección es la de la conexión.
"""

import ipaddress

from django.conf import settings
from rest_framework import throttling


def ip_de(request):
    """La IP del cliente, o None si no hay petición. Si la cabecera falta o no es una IP, la de la conexión."""
    if request is None:
        return None
    if settings.CABECERA_IP:
        try:
            texto = (
                request.headers.get(settings.CABECERA_IP, "").strip().split("%")[0]
            )  # «%eth0»: PostgreSQL no lo guarda
            return str(ipaddress.ip_address(texto))
        except ValueError:
            pass
    return request.META.get("REMOTE_ADDR") or None


class _PorIp:
    """El límite de DRF toma toda la cabecera X-Forwarded-For como identidad: cambiándola en cada intento, no limita."""

    def get_ident(self, request):
        return ip_de(request) or "sin-ip"


class LimiteAnonimo(_PorIp, throttling.AnonRateThrottle):
    pass


class LimiteUsuario(_PorIp, throttling.UserRateThrottle):
    pass


class LimitePorVista(_PorIp, throttling.ScopedRateThrottle):
    pass


class LimitePublico(LimiteAnonimo):
    """Nombre, logo y token CSRF (AUD-91): los pide toda la app al abrir, con sesión o sin ella, y se cuentan aparte.

    Con el límite sin sesión, una oficina entera detrás de una sola IP se quedaba sin logo y sin poder entrar.
    """

    scope = "publica"
