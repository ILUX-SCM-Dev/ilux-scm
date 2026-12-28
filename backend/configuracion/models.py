"""Configuración de la empresa y unidades (#63, D19, D20).

Todo lo propio de una empresa (nombre, logo, color, datos del formato, prefijos, opciones del flujo, unidades)
vive aquí y lo cambia el administrador desde la app. El código no trae nada de un cliente en particular.
"""

import hashlib

from django.core.signals import request_finished, request_started
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models

# Las unidades se leen muchas veces por petición (una por elemento del catálogo): se guardan en memoria solo
# mientras dura la petición. No se usa la caché compartida para que un cambio se vea de inmediato en todos los
# procesos y para que las pruebas que deshacen la transacción no dejen datos viejos.
_memo = {}


def limpiar_memo(**kwargs):
    _memo.clear()


request_started.connect(limpiar_memo, dispatch_uid="configuracion-memo-inicio")
request_finished.connect(limpiar_memo, dispatch_uid="configuracion-memo-fin")

NOMBRE_INICIAL = "Mi empresa"  # el de una instalación nueva, antes de configurarla

color_hex = RegexValidator(r"^#[0-9A-Fa-f]{6}$", "Usa un color en formato #RRGGBB.")


class Empresa(models.Model):
    """Una sola fila (pk=1). Se lee con Empresa.actual()."""

    nombre = models.CharField(max_length=120, default=NOMBRE_INICIAL)
    nit = models.CharField(max_length=30, blank=True)
    direccion = models.CharField(max_length=200, blank=True)
    telefono = models.CharField(max_length=60, blank=True)
    correo = models.EmailField(blank=True)
    # Logo en la base (D25: nada permanente en el disco de App Platform). PNG o JPEG, máximo 512 KB
    logo = models.BinaryField(null=True, blank=True, editable=True)
    logo_tipo = models.CharField(max_length=20, blank=True)
    # Color de relleno de botones y navegación. El texto encima es oscuro: se exige contraste ≥ 4,5:1
    color_principal = models.CharField(max_length=7, default="#F3B600", validators=[color_hex])
    # Datos del formato de la remisión (D10). Ej.: código OP-I-F-01, versión 03, vigencia 2023-09-23
    formato_remision_codigo = models.CharField(max_length=30, blank=True)
    formato_remision_version = models.CharField(max_length=10, blank=True)
    formato_remision_vigencia = models.DateField(null=True, blank=True)
    # Datos del formato de la solicitud (#37, §11): los asigna el sistema de gestión de la empresa
    formato_solicitud_codigo = models.CharField(max_length=30, blank=True)
    formato_solicitud_version = models.CharField(max_length=10, blank=True)
    formato_solicitud_vigencia = models.DateField(null=True, blank=True)
    # Datos del formato del soporte de recepción (#51, §11.1): los asigna el sistema de gestión de la empresa
    formato_recepcion_codigo = models.CharField(max_length=30, blank=True)
    formato_recepcion_version = models.CharField(max_length=10, blank=True)
    formato_recepcion_vigencia = models.DateField(null=True, blank=True)
    # Consecutivos (D9, #22): los números viven en la tabla Consecutivo
    prefijo_solicitud = models.CharField(
        max_length=10, default="SOL", validators=[RegexValidator(r"^[A-Z0-9]{1,10}$", "Solo mayúsculas y números.")]
    )
    digitos_remision = models.PositiveSmallIntegerField(
        default=4, validators=[MinValueValidator(3), MaxValueValidator(8)]
    )
    solicitud_reinicia_anual = models.BooleanField(
        default=True, help_text="El número de solicitud vuelve a 0001 cada año (SOL-2027-0001)."
    )
    # Opciones del flujo (D20)
    aprobacion_cliente_con_cotizacion = models.BooleanField(
        default=True, help_text="Con la casilla Cotización, la solicitud pide además la aprobación del cliente (D2)."
    )
    remision_manual = models.BooleanField(
        default=True, help_text="Almacén puede crear una remisión otro día sobre una solicitud (D14)."
    )
    sesion_horas = models.PositiveSmallIntegerField(
        default=12,
        validators=[MinValueValidator(1), MaxValueValidator(24)],
        help_text="Horas que dura una sesión desde que se inicia (D26).",
    )
    version = models.PositiveIntegerField(default=0)
    actualizada_en = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "configuración de la empresa"
        verbose_name_plural = "configuración de la empresa"

    def __str__(self):
        return self.nombre

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("La configuración de la empresa no se borra.")

    @classmethod
    def actual(cls):
        """La configuración vigente (una consulta liviana por llamada)."""
        return cls.objects.get_or_create(pk=1)[0]

    @property
    def tiene_logo(self):
        return bool(self.logo)

    @property
    def huella_logo(self):
        """Cambia solo si cambia la imagen. La versión no sirve: al recrear la base se repite (AUD-87)."""
        return hashlib.sha256(bytes(self.logo)).hexdigest()[:16] if self.logo else ""

    @property
    def falta_identidad(self):
        """Lo que el administrador todavía no ha puesto: «nombre», «logo»."""
        return [
            *(["nombre"] if self.nombre.strip() == NOMBRE_INICIAL else []),
            *([] if self.logo else ["logo"]),
        ]


class Unidad(models.Model):
    """Unidades de medida del catálogo (D13). Salen de la base de cada empresa, no del código."""

    codigo = models.CharField(
        max_length=10,
        unique=True,
        validators=[RegexValidator(r"^[A-Z0-9_]{1,10}$", "Solo mayúsculas, números y guion bajo.")],
    )
    nombre = models.CharField(max_length=40)
    admite_decimales = models.BooleanField(default=False, help_text="Ej.: metros y kilos sí; unidades no.")
    activa = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]
        verbose_name_plural = "unidades"

    def __str__(self):
        return f"{self.nombre} ({self.codigo})"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        limpiar_memo()

    def delete(self, *args, **kwargs):
        raise ValueError("Una unidad no se borra: se desactiva (el catálogo y los documentos la usan).")


def unidades():
    """{codigo: {"nombre", "admite_decimales", "activa"}} de todas las unidades (una consulta por petición)."""
    if "unidades" not in _memo:
        _memo["unidades"] = {
            u.codigo: {"nombre": u.nombre, "admite_decimales": u.admite_decimales, "activa": u.activa}
            for u in Unidad.objects.all()
        }
    return _memo["unidades"]


class Consecutivo(models.Model):
    """Último número usado de cada serie (#22). Se bloquea la fila al tomar un número: nunca hay duplicados aunque
    varias personas generen al mismo tiempo, y un número usado no se reutiliza (D7)."""

    class Tipo(models.TextChoices):
        SOLICITUD = "SOLICITUD", "Solicitud"
        REMISION = "REMISION", "Remisión"

    tipo = models.CharField(max_length=10, choices=Tipo.choices)
    anio = models.PositiveSmallIntegerField(default=0, help_text="0 = serie sin año (remisiones)")
    ultimo = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tipo", "anio"], name="consecutivo_unico_por_tipo_y_anio")]

    def __str__(self):
        return f"{self.get_tipo_display()} {self.anio or ''} · último {self.ultimo}".replace("  ", " ")
