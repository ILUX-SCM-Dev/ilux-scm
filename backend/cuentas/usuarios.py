"""Datos del usuario que ve la PWA: quién es, su perfil y lo que puede hacer (#19)."""

from django.contrib.auth import get_user_model

from .models import Ficha
from .permisos import PERFILES, perfil_de, permisos_de


def cuenta_de(escrito):
    """El usuario tal como está guardado, sin distinguir mayúsculas (AUD-131): el celular pone la primera en mayúscula.

    La app los crea en minúscula, pero por comando pueden tener mayúsculas y siguen entrando. Si hubiera dos que solo
    cambian en eso, manda el que se escribió igual. Si no hay ninguno devuelve lo escrito: quien llama revisa la clave
    de todos modos y responde lo mismo, así no se sabe si el usuario existe."""
    nombres = list(get_user_model().objects.filter(username__iexact=escrito).values_list("username", flat=True))
    if escrito in nombres or not nombres:
        return escrito
    return escrito.lower() if escrito.lower() in nombres else nombres[0]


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
