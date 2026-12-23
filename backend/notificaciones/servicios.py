"""Qué notificaciones ve cada quien (#55, D22): solo las propias. La API y la bandeja usan esto."""

from .models import Notificacion

ESTADOS = ("no_leidas", "leidas")


def mias(usuario, estado=""):
    """Las notificaciones de `usuario`, de la más nueva a la más vieja (`-creada`, `-id`: la paginación no repite).
    `estado`: "no_leidas", "leidas" o vacío para todas."""
    qs = Notificacion.objects.filter(destinatario=usuario).order_by("-creada", "-id")
    if estado == "no_leidas":
        qs = qs.filter(leida_en__isnull=True)
    elif estado == "leidas":
        qs = qs.filter(leida_en__isnull=False)
    return qs


def sin_leer(usuario):
    return mias(usuario, "no_leidas").count()
