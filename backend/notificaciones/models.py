"""Notificaciones guardadas (#66, D22): quien estaba sin señal o con la app cerrada las ve al volver.

Solo se guardan los avisos dirigidos a una persona (solicitud enviada, devuelta, autorizada…). Los de refresco
(`*.cambio`: catálogo, proyectos, una solicitud que cambió) no se guardan: al volver, la pantalla pide los datos.
"""

from django.conf import settings
from django.db import models


class Notificacion(models.Model):
    destinatario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notificaciones")
    tipo = models.CharField(max_length=60)
    objeto_id = models.CharField(max_length=64)  # el mismo identificador que viaja por el WebSocket
    creada = models.DateTimeField(auto_now_add=True)
    leida_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-creada", "-id"]
        indexes = [models.Index(fields=["destinatario", "leida_en", "-creada"])]

    def __str__(self):
        return f"{self.tipo} → {self.destinatario}"
