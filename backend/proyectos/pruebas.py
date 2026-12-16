"""Ayuda para las pruebas: un proyecto con su cliente (#65)."""

from .models import Cliente, Proyecto


def proyecto(nombre="Proyecto A", cliente="Cliente de prueba", **extra):
    c, _ = Cliente.objects.get_or_create(nombre=cliente)
    return Proyecto.objects.create(nombre=nombre, cliente=c, **extra)
