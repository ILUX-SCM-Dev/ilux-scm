"""Proyectos y clientes (#65, D21): se eligen de una lista, nunca se escriben a mano.

Los crean, editan y archivan la líder y el administrador. Un proyecto o cliente con historial no se borra: se
archiva y deja de salir en las listas, pero los documentos viejos lo siguen mostrando.
"""

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower, Upper


class Cliente(models.Model):
    nombre = models.CharField(max_length=200, unique=True)
    nit = models.CharField(max_length=30, blank=True)
    archivado = models.BooleanField(default=False)
    creado_en = models.DateTimeField(auto_now_add=True)
    version = models.PositiveIntegerField(default=1)  # control de cambios simultáneos (AUD-07)

    class Meta:
        ordering = ["nombre"]
        # Sin importar mayúsculas: "Cliente uno" y "CLIENTE UNO" son el mismo (también si llegan a la vez)
        constraints = [models.UniqueConstraint(Lower("nombre"), name="cliente_nombre_unico_sin_mayusculas")]

    def __str__(self):
        return self.nombre


class Proyecto(models.Model):
    nombre = models.CharField(max_length=200)
    # Número interno del proyecto u obra (opcional, único si se escribe). El número de servicio por solicitud es P10
    codigo = models.CharField(max_length=40, blank=True)
    cliente = models.ForeignKey(Cliente, on_delete=models.PROTECT, related_name="proyectos")
    archivado = models.BooleanField(default=False)
    creado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)
    version = models.PositiveIntegerField(default=1)  # control de cambios simultáneos (AUD-07)

    class Meta:
        ordering = ["nombre"]
        constraints = [
            models.UniqueConstraint("cliente", Lower("nombre"), name="proyecto_unico_por_cliente"),
            models.UniqueConstraint(Upper("codigo"), condition=~Q(codigo=""), name="proyecto_codigo_unico"),
        ]
        indexes = [models.Index(fields=["archivado", "nombre"])]

    def __str__(self):
        return self.nombre

    @property
    def activo(self):
        return not self.archivado
