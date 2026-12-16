"""Ayudas para las pruebas de todos los módulos (#19)."""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group


def usuario(username, perfil=None, password="x", **extra):
    """Crea un usuario con su perfil (OPERATIVO, ALMACEN, LIDER, DIRECTOR o ADMIN)."""
    u = get_user_model().objects.create_user(username, password=password, **extra)
    if perfil:
        # get_or_create: las pruebas con TransactionTestCase vacían las tablas, incluidos los grupos de la migración
        u.groups.add(Group.objects.get_or_create(name=perfil)[0])
    return u
