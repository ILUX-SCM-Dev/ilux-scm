"""Datos del usuario que ve la PWA. Los perfiles de V1 llegan con #19; mientras tanto: ADMIN u OPERADOR."""


def es_admin(user):
    return bool(user.is_staff or user.is_superuser)


def datos_usuario(user):
    return {
        "id": user.id,
        "username": user.username,
        "nombre": user.get_full_name() or user.username,
        "rol": "ADMIN" if es_admin(user) else "OPERADOR",
    }
