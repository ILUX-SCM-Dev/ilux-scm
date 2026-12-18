"""Datos de la cuenta que Django no trae (#20). El usuario sigue siendo el User de Django."""

from django.conf import settings
from django.db import models


class Ficha(models.Model):
    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, primary_key=True, related_name="ficha"
    )
    # Con una clave temporal (creada o restablecida por la líder o el administrador) la persona debe cambiarla al
    # entrar: hasta hacerlo, la API solo le deja usar /api/auth/. Así la clave temporal nadie la sigue conociendo.
    debe_cambiar_clave = models.BooleanField(default=False)
    clave_cambiada_en = models.DateTimeField(null=True, blank=True)
    # Cédula (decisión del 18 dic, reemplaza Q7): opcional, la escribe quien gestiona usuarios y solo ellos la ven.
    # Con ella la persona queda como receptor disponible en la remisión del prototipo (Empleado) hasta el #46
    cedula = models.CharField(max_length=15, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["cedula"], condition=~models.Q(cedula=""), name="cedula_unica_si_se_escribe"
            )
        ]

    def __str__(self):
        return f"Ficha de {self.usuario}"


def ficha_de(user):
    return Ficha.objects.get_or_create(usuario=user)[0]
