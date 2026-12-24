"""Recepción de una remisión en la obra (#48, #49, #50; D16, D10, D11, P2, P7).

Quien escanea el QR con su sesión (Operativo/Ingeniería) confirma cada elemento (recibido o con novedad, con la
cantidad real) y firma. La primera firma que llega gana (P2): `remision` es única. Una recepción firmada no se
modifica; las correcciones van por una versión nueva de la remisión (D7, #44) y la recepción queda ligada a la
versión que se firmó.
"""

import uuid

from django.conf import settings
from django.db import models

from cuentas.nombres import nombre_al_firmar


class Recepcion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)  # se crea en el celular (D11)
    remision = models.OneToOneField("remisiones.Remision", on_delete=models.PROTECT, related_name="recepcion")
    version = models.ForeignKey(
        "remisiones.VersionRemision", on_delete=models.PROTECT, related_name="recepciones", help_text="La que se firmó"
    )
    # La remisión se modificó mientras el receptor estaba sin señal: se acepta lo que firmó y se avisa (05-sin-conexion)
    version_desactualizada = models.BooleanField(default=False)
    receptor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="recepciones")
    # AUD-52: el nombre con que firmó, el mismo del PDF del soporte. Vacío en recepciones anteriores a este campo
    receptor_nombre = models.CharField(max_length=310, blank=True, default="", db_default="", editable=False)
    # La imagen vive en la base (D25, #156). Vacía solo si el archivo ya no estaba al migrar una recepción anterior
    imagen_firma = models.ForeignKey(
        "auditoria.ImagenFirma", on_delete=models.PROTECT, null=True, blank=True, editable=False, related_name="+"
    )
    firma_sha256 = models.CharField(max_length=64)
    firmada_en_dispositivo = models.DateTimeField(null=True, blank=True)
    recibida_en = models.DateTimeField(auto_now_add=True)
    con_novedades = models.BooleanField(default=False)
    # #51 (D25, RN9): PDF oficial del soporte de recepción, armado al recibir desde la foto de la versión firmada;
    # se guarda una sola vez y nunca se sobrescribe. Las recepciones anteriores al #51 lo arman al primer pedido
    pdf_oficial = models.BinaryField(null=True, blank=True, editable=False)
    pdf_sha256 = models.CharField(max_length=64, blank=True, editable=False)

    def __str__(self):
        return f"Recepción de {self.remision}"

    @property
    def firmante(self):
        return nombre_al_firmar(self.receptor_nombre, self.receptor)


class RecepcionElemento(models.Model):
    class Resultado(models.TextChoices):
        RECIBIDO = "RECIBIDO", "Recibido"
        NOVEDAD = "NOVEDAD", "Recibido con novedad"

    recepcion = models.ForeignKey(Recepcion, on_delete=models.CASCADE, related_name="elementos")
    elemento = models.ForeignKey("remisiones.ElementoRemision", on_delete=models.PROTECT, related_name="+")
    resultado = models.CharField(max_length=10, choices=Resultado.choices)
    recibido = models.DecimalField(max_digits=12, decimal_places=2)  # columna R (P7)
    novedad = models.TextField(blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["recepcion", "elemento"], name="un_resultado_por_elemento")]

    def __str__(self):
        return f"{self.get_resultado_display()} · {self.elemento_id}"
