"""Respuestas guardadas de las acciones que llegan de la cola del celular (#25, D11).

El celular manda cada acción con la cabecera Idempotency-Key (un UUID). Si la señal se corta justo después de que el
servidor guardó, el celular reenvía la misma acción: el servidor devuelve la respuesta guardada sin repetirla.
"""

from django.conf import settings
from django.db import models


class AccionSincronizada(models.Model):
    clave = models.UUIDField(primary_key=True, help_text="Idempotency-Key que mandó el celular")
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    metodo = models.CharField(max_length=8)
    ruta = models.CharField(max_length=200)
    # SHA-256 de método, ruta y contenido (AUD-06). Vacía en los registros anteriores
    huella = models.CharField(max_length=64, blank=True, default="")
    estado_http = models.PositiveSmallIntegerField()
    respuesta = models.JSONField(null=True, blank=True)
    recibida_en = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "acción sincronizada"
        verbose_name_plural = "acciones sincronizadas"

    def __str__(self):
        return f"{self.metodo} {self.ruta} · {self.estado_http}"
