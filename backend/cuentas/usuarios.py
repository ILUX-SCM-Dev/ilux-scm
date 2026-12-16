"""Datos del usuario que ve la PWA: quién es, su perfil y lo que puede hacer (#19)."""

from .models import Ficha
from .permisos import PERFILES, perfil_de, permisos_de


def datos_usuario(user):
    perfil = perfil_de(user)
    return {
        "id": user.id,
        "username": user.username,
        "nombre": user.get_full_name() or user.username,
        "perfil": perfil,
        "perfil_nombre": PERFILES.get(perfil, "Sin perfil"),
        "permisos": permisos_de(user),
        "debe_cambiar_clave": Ficha.objects.filter(usuario=user, debe_cambiar_clave=True).exists(),
    }
