"""Bloqueo por intentos fallidos de inicio de sesión (D26)."""

from django.core.cache import cache
from django.utils import timezone

MAX_INTENTOS = 5  # fallos seguidos permitidos por usuario
BLOQUEO_SEGUNDOS = 15 * 60


class ControlIntentos:
    """Cuenta los intentos por nombre de usuario (exista o no, para no revelar cuáles existen).

    El intento se cuenta ANTES de revisar la clave y de forma atómica (AUD-68). Contarlo después deja pasar una ráfaga:
    los que llegan al mismo tiempo leen todos el mismo número. Entrar bien borra el conteo.
    """

    @staticmethod
    def _clave(usuario):
        return "login-intentos:" + (usuario or "").strip().lower()[:150]

    @classmethod
    def apartar(cls, usuario):
        """Aparta un intento. Devuelve (segundos de espera, es el último): si hay espera, la clave no se revisa."""
        clave = cls._clave(usuario)
        ahora = timezone.now().timestamp()
        cache.add(clave, 0, BLOQUEO_SEGUNDOS)  # si ya existe, no lo toca
        try:
            n = cache.incr(clave)
        except ValueError:  # venció entre las dos líneas
            n = 0
        # Con Valkey caído, incr también responde 0 y se puede seguir entrando (config/cache_tolerante.py)
        if n > MAX_INTENTOS:
            return max(1, int(cache.get(clave + ":hasta", ahora + BLOQUEO_SEGUNDOS) - ahora)), False
        # Los 15 minutos corren desde el último intento permitido; los rechazados no los alargan
        cache.touch(clave, BLOQUEO_SEGUNDOS)
        cache.set(clave + ":hasta", ahora + BLOQUEO_SEGUNDOS, BLOQUEO_SEGUNDOS)
        return 0, n == MAX_INTENTOS

    @classmethod
    def limpiar(cls, usuario):
        cache.delete_many([cls._clave(usuario), cls._clave(usuario) + ":hasta"])
