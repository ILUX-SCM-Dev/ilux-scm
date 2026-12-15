"""Bloqueo por intentos fallidos de inicio de sesión (D26)."""

from django.core.cache import cache
from django.utils import timezone

MAX_INTENTOS = 5  # fallos seguidos permitidos por usuario
BLOQUEO_SEGUNDOS = 15 * 60


class ControlIntentos:
    """Cuenta los fallos de inicio de sesión por nombre de usuario (exista o no, para no revelar cuáles existen)."""

    @staticmethod
    def _clave(usuario):
        return "login-fallos:" + (usuario or "").strip().lower()[:150]

    @classmethod
    def segundos_de_bloqueo(cls, usuario):
        datos = cache.get(cls._clave(usuario))
        if datos and datos["fallos"] >= MAX_INTENTOS:
            return max(1, int(datos["hasta"] - timezone.now().timestamp()))
        return 0

    @classmethod
    def registrar_fallo(cls, usuario):
        """Suma un fallo y devuelve True si con este quedó bloqueado."""
        clave = cls._clave(usuario)
        datos = cache.get(clave) or {"fallos": 0, "hasta": 0}
        datos["fallos"] += 1
        datos["hasta"] = timezone.now().timestamp() + BLOQUEO_SEGUNDOS
        cache.set(clave, datos, BLOQUEO_SEGUNDOS)
        return datos["fallos"] == MAX_INTENTOS

    @classmethod
    def limpiar(cls, usuario):
        cache.delete(cls._clave(usuario))
