import uuid
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.utils import timezone

from catalogo.models import Material
from configuracion.consecutivos import formato_remision, siguiente_remision


class Empleado(models.Model):
    """Quien puede recibir: el técnico o cualquier empleado de la empresa."""

    nombre = models.CharField(max_length=150)
    cedula = models.CharField(max_length=20, unique=True)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]

    def __str__(self):
        return f"{self.nombre} ({self.cedula})"


class RemisionPrototipo(models.Model):
    class Estado(models.TextChoices):
        BORRADOR = "BORRADOR", "Borrador"
        FIRMADA = "FIRMADA", "Firmada"
        ANULADA = "ANULADA", "Anulada"

    # UUID generado por el cliente: permite trabajar sin conexión y reenviar sin duplicar
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # El número oficial se asigna al firmar
    numero = models.PositiveIntegerField(unique=True, null=True, blank=True, editable=False)
    proyecto = models.ForeignKey("proyectos.Proyecto", on_delete=models.PROTECT, related_name="remisiones_prototipo")
    entregada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="remisiones_prototipo_entregadas"
    )
    recibida_por = models.ForeignKey(Empleado, on_delete=models.PROTECT, related_name="remisiones_prototipo_recibidas")
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.BORRADOR)
    observaciones = models.TextField(blank=True)
    creada_en = models.DateTimeField(auto_now_add=True)
    actualizada_en = models.DateTimeField(auto_now=True)
    firmada_en = models.DateTimeField(null=True, blank=True)
    # Anulación (solo desde FIRMADA, con motivo obligatorio)
    motivo_anulacion = models.TextField(blank=True)
    anulada_en = models.DateTimeField(null=True, blank=True)
    anulada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="remisiones_prototipo_anuladas",
    )

    class Meta:
        ordering = ["-creada_en"]

    def __str__(self):
        return f"Remisión {self.numero_formato or 'borrador'} - {self.proyecto}"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            anterior = RemisionPrototipo.objects.filter(pk=self.pk).values_list("estado", flat=True).first()
            if anterior == self.Estado.ANULADA:
                raise ValidationError("Una remisión anulada no se puede modificar.")
            if anterior == self.Estado.FIRMADA and self.estado != self.Estado.ANULADA:
                raise ValidationError("Una remisión firmada no se puede modificar: anúlala y crea una nueva.")
        super().save(*args, **kwargs)

    @property
    def numero_formato(self):
        return formato_remision(self.numero)

    @transaction.atomic
    def firmar(self, archivo_firma, nombre, cedula, ip=None):
        if self.estado != self.Estado.BORRADOR:
            raise ValidationError("Solo se puede firmar una remisión en borrador.")
        if not self.items.exists():
            raise ValidationError("La remisión no tiene ítems.")
        if not (nombre or "").strip() or not (cedula or "").strip():
            raise ValidationError("La firma requiere nombre y cédula de quien recibe.")
        Firma.objects.create(remision=self, imagen=archivo_firma, nombre=nombre.strip(), cedula=cedula.strip(), ip=ip)
        self.numero = siguiente_remision()  # #22: serie de la configuración, con bloqueo de fila
        self.estado = self.Estado.FIRMADA
        self.firmada_en = timezone.now()
        self.save()

    @transaction.atomic
    def anular(self, usuario, motivo):
        if self.estado != self.Estado.FIRMADA:
            raise ValidationError("Solo se puede anular una remisión firmada (un borrador se elimina).")
        motivo = (motivo or "").strip()
        if len(motivo) < 5:
            raise ValidationError("Escribe el motivo de la anulación (mínimo 5 caracteres).")
        self.estado = self.Estado.ANULADA
        self.motivo_anulacion = motivo
        self.anulada_en = timezone.now()
        self.anulada_por = usuario
        self.save()


class ItemRemisionPrototipo(models.Model):
    remision = models.ForeignKey(RemisionPrototipo, on_delete=models.CASCADE, related_name="items")
    material = models.ForeignKey(Material, on_delete=models.PROTECT)
    cantidad = models.DecimalField(max_digits=12, decimal_places=2)
    observacion = models.CharField(max_length=255, blank=True)
    # Solo herramientas/equipos: fecha en la que se espera la devolución
    devolver_antes_de = models.DateField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["remision", "material"], name="material_unico_por_remision"),
            models.CheckConstraint(condition=models.Q(cantidad__gt=0), name="cantidad_positiva"),
        ]

    def __str__(self):
        return f"{self.cantidad} {self.material.unidad} - {self.material.nombre}"

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        self._validar_borrador()
        return super().delete(*args, **kwargs)

    def _validar_borrador(self):
        if self.remision.estado != RemisionPrototipo.Estado.BORRADOR:
            raise ValidationError("Solo se pueden modificar ítems de una remisión en borrador.")

    def clean(self):
        self._validar_borrador()
        cantidad = Decimal(str(self.cantidad))
        if cantidad <= 0:
            raise ValidationError("La cantidad debe ser mayor que cero.")
        if not self.material.admite_decimales and cantidad != cantidad.to_integral_value():
            raise ValidationError(
                f"'{self.material.nombre}' se maneja en {self.material.unidad}: la cantidad debe ser un número entero."
            )


class Firma(models.Model):
    remision = models.OneToOneField(RemisionPrototipo, on_delete=models.PROTECT, related_name="firma")
    imagen = models.FileField(upload_to="firmas/%Y/%m/")
    nombre = models.CharField(max_length=150)
    cedula = models.CharField(max_length=20)
    firmada_en = models.DateTimeField(auto_now_add=True)
    ip = models.GenericIPAddressField(null=True, blank=True)

    def __str__(self):
        return f"Firma de {self.nombre} ({self.remision})"


class Devolucion(models.Model):
    """Registro de que una herramienta o equipo entregado fue devuelto."""

    item = models.OneToOneField(ItemRemisionPrototipo, on_delete=models.PROTECT, related_name="devolucion")
    devuelta_en = models.DateTimeField(default=timezone.now)
    recibida_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="devoluciones_recibidas"
    )
    observacion = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-devuelta_en"]

    def __str__(self):
        return f"Devolución de {self.item}"


# ---------------------------------------------------------------- remisión nueva (Fase 3, #40 en adelante)
# Ver docs/diseno/01-modelo-de-datos.md y 02-estados.md. Convive con el prototipo de arriba hasta #46.


class Remision(models.Model):
    """Despacho de almacén ligado siempre a una solicitud (D14). En preparación es una copia de trabajo: la
    solicitud original no se toca (§7.2). Al generarla (#41) recibe número; desde ahí cada cambio es una versión
    nueva (D7)."""

    class Estado(models.TextChoices):
        EN_PREPARACION = "EN_PREPARACION", "En preparación"
        GENERADA = "GENERADA", "Generada"
        DESPACHADA = "DESPACHADA", "Despachada"
        PENDIENTE_ENTREGA = "PENDIENTE_ENTREGA", "Pendiente de entrega"
        RECIBIDA = "RECIBIDA", "Recibida"
        RECIBIDA_NOVEDADES = "RECIBIDA_NOVEDADES", "Recibida con novedades"
        ANULADA = "ANULADA", "Anulada"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    numero = models.PositiveIntegerField(unique=True, null=True, blank=True, editable=False)  # al generar (#41, D9)
    solicitud = models.ForeignKey("solicitudes.Solicitud", on_delete=models.PROTECT, related_name="remisiones")
    proyecto = models.ForeignKey("proyectos.Proyecto", on_delete=models.PROTECT, related_name="remisiones")
    cliente = models.ForeignKey(
        "proyectos.Cliente", on_delete=models.PROTECT, null=True, blank=True, related_name="remisiones"
    )
    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.EN_PREPARACION)
    es_ultima = models.BooleanField(default=False)  # cierra la solicitud al generar (D5)
    creada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="remisiones_creadas"
    )
    generada_en = models.DateTimeField(null=True, blank=True)  # #41
    generada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="remisiones_generadas"
    )
    # Despacho (#43, D15): solo el nombre de quien la transporta, texto libre; nadie "recibe asignada" (D16)
    conductor = models.CharField(max_length=150, blank=True)
    despachada_en = models.DateTimeField(null=True, blank=True)
    despachada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="remisiones_despachadas"
    )
    # #44 (D7, D29): anulación y "pendiente de entrega" con su motivo. El número de una anulada no se reutiliza
    anulada_en = models.DateTimeField(null=True, blank=True)
    anulada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="remisiones_anuladas"
    )
    motivo_anulacion = models.TextField(blank=True)
    no_entregada_en = models.DateTimeField(null=True, blank=True)
    no_entregada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    motivo_no_entrega = models.TextField(blank=True)
    creada_en = models.DateTimeField(auto_now_add=True)
    actualizada_en = models.DateTimeField(auto_now=True)
    version = models.PositiveIntegerField(default=1)  # control de cambios simultáneos (AUD-07)

    class Meta:
        ordering = ["-creada_en"]
        indexes = [models.Index(fields=["estado"]), models.Index(fields=["solicitud", "estado"])]

    def __str__(self):
        return f"Remisión {self.numero_texto or 'en preparación'} de {self.solicitud}"

    @property
    def numero_texto(self):
        """El número como se imprime (cuatro dígitos por defecto, D9), o None en preparación."""
        return formato_remision(self.numero)

    @property
    def vigente(self):
        """La versión que vale (AUD-41): la única marcada `vigente`. En preparación es siempre la 1."""
        return self.versiones.defer("pdf_oficial").get(vigente=True)


class VersionRemision(models.Model):
    """Lo que lleva la remisión. La 1 se edita libre en preparación (D5); desde la 2, con motivo (D7, #44).

    AUD-41: exactamente una versión `vigente` por remisión; es la única que cuenta para el saldo. Una versión nueva
    (#44) apaga la anterior, que se conserva tal cual con su contenido y su firma.
    AUD-36: al generar (y en cada versión nueva) se guarda `contenido`, la foto comercial de lo que se emitió (con
    los nombres del catálogo, el proyecto y el cliente de ese momento) y su huella. Los documentos (#45) salen de
    ahí. Una versión generada antes de esta migración no tiene foto y se muestra con los datos actuales, avisado.
    """

    remision = models.ForeignKey(Remision, on_delete=models.CASCADE, related_name="versiones")
    numero = models.PositiveSmallIntegerField(default=1)
    vigente = models.BooleanField(default=True)
    motivo = models.TextField(blank=True)
    contenido = models.JSONField(null=True, blank=True)
    contenido_sha256 = models.CharField(max_length=64, blank=True)
    # #45 (D25): PDF oficial de esta versión, armado al generarla o modificarla; nunca se sobrescribe
    pdf_oficial = models.BinaryField(null=True, blank=True, editable=False)
    pdf_sha256 = models.CharField(max_length=64, blank=True)
    creada_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    creada_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["remision", "numero"]
        constraints = [
            models.UniqueConstraint(fields=["remision", "numero"], name="version_remision_unica"),
            models.UniqueConstraint(
                fields=["remision"], condition=models.Q(vigente=True), name="una_version_vigente_por_remision"
            ),
        ]

    def __str__(self):
        return f"Versión {self.numero} de {self.remision_id}"


class ElementoRemision(models.Model):
    version = models.ForeignKey(VersionRemision, on_delete=models.CASCADE, related_name="elementos")
    material = models.ForeignKey(Material, on_delete=models.PROTECT, related_name="+")
    cantidad = models.DecimalField(max_digits=12, decimal_places=2)  # enviado (columna E)
    pendiente = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)  # columna P, al generar
    observacion = models.CharField(max_length=255, blank=True)
    orden = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["orden", "id"]

    def __str__(self):
        return f"{self.material_id} × {self.cantidad}"
