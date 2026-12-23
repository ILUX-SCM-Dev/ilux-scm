"""Solicitud de materiales, herramientas y equipos (§6, §10.1) con sus estados (#27).

El estado solo cambia en `solicitudes.servicios` (D23): ninguna vista ni serializer lo toca. Sin valores en pesos.
"""

import uuid

from django.conf import settings
from django.db import models

from cuentas.nombres import nombre_al_firmar


class Solicitud(models.Model):
    class Estado(models.TextChoices):
        EN_ELABORACION = "EN_ELABORACION", "En elaboración"
        EN_REVISION = "EN_REVISION", "En revisión"
        DEVUELTA = "DEVUELTA", "Devuelta para corrección"
        PENDIENTE_APROBACION_CLIENTE = "PENDIENTE_APROBACION_CLIENTE", "Pendiente de aprobación del cliente"
        PENDIENTE_AUTORIZACION = "PENDIENTE_AUTORIZACION", "Pendiente de autorización"
        AUTORIZADA = "AUTORIZADA", "Autorizada para almacén"
        EN_PROCESO_DESPACHO = "EN_PROCESO_DESPACHO", "En proceso de despacho"
        REMISIONADA = "REMISIONADA", "Remisionada completamente"
        CANCELADA = "CANCELADA", "Cancelada"

    class Horario(models.TextChoices):
        DIURNO = "DIURNO", "Diurno"
        NOCTURNO = "NOCTURNO", "Nocturno"

    # UUID generado en el celular: se puede crear sin señal y reenviar sin duplicar (D11)
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # Se asigna al enviar por primera vez (SOL-2027-0001); un número nunca se reutiliza (D7)
    numero = models.CharField(max_length=30, unique=True, null=True, blank=True)
    proyecto = models.ForeignKey(
        "proyectos.Proyecto", null=True, blank=True, on_delete=models.PROTECT, related_name="solicitudes"
    )
    # Copia al enviar: si después el proyecto cambia de cliente, la solicitud no cambia
    cliente = models.ForeignKey(
        "proyectos.Cliente", null=True, blank=True, on_delete=models.PROTECT, related_name="solicitudes"
    )
    solicitante = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="solicitudes")
    fecha_requerida = models.DateField(null=True, blank=True)
    numero_servicio = models.PositiveBigIntegerField(null=True, blank=True)  # P10, pendiente con ILUX
    numero_cotizacion_interna = models.CharField(max_length=40, blank=True)

    tipo_material = models.BooleanField(default=False)
    tipo_herramientas = models.BooleanField(default=False)
    tipo_equipo_seguridad = models.BooleanField(default=False)
    tipo_cotizacion = models.BooleanField(default=False)

    observaciones = models.TextField(blank=True)
    tecnicos = models.PositiveSmallIntegerField(null=True, blank=True)
    auxiliares = models.PositiveSmallIntegerField(null=True, blank=True)
    horas = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    dias = models.PositiveSmallIntegerField(null=True, blank=True)
    horario = models.CharField(max_length=10, choices=Horario.choices, blank=True)
    vehiculo_empresa = models.BooleanField(default=False)
    viaticos = models.BooleanField(default=False)

    estado = models.CharField(max_length=30, choices=Estado.choices, default=Estado.EN_ELABORACION, db_index=True)
    motivo_cancelacion = models.TextField(blank=True)
    # Lo que pidió el solicitante la primera vez que la envió: nunca se sobrescribe (§7.2)
    original = models.JSONField(null=True, blank=True, editable=False)
    creada_en = models.DateTimeField(auto_now_add=True)
    enviada_en = models.DateTimeField(null=True, blank=True)
    actualizada_en = models.DateTimeField(auto_now=True)
    # Control de cambios simultáneos: quien guarda con una versión vieja recibe 409 y recarga
    version = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["-creada_en"]
        indexes = [models.Index(fields=["estado", "-creada_en"]), models.Index(fields=["solicitante", "-creada_en"])]

    def __str__(self):
        return self.numero or f"Provisional {str(self.id)[:8]}"

    @property
    def autorizada_por_alguien(self):
        return self.autorizaciones.exists()


class ElementoSolicitud(models.Model):
    solicitud = models.ForeignKey(Solicitud, on_delete=models.CASCADE, related_name="elementos")
    material = models.ForeignKey("catalogo.Material", on_delete=models.PROTECT, related_name="+")
    cantidad = models.DecimalField(max_digits=12, decimal_places=2)
    observacion = models.CharField(max_length=255, blank=True)
    orden = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["orden", "id"]

    def __str__(self):
        return f"{self.material} × {self.cantidad}"


class ActividadSolicitud(models.Model):
    solicitud = models.ForeignKey(Solicitud, on_delete=models.CASCADE, related_name="actividades")
    orden = models.PositiveSmallIntegerField(default=0)
    descripcion = models.TextField()

    class Meta:
        ordering = ["orden", "id"]

    def __str__(self):
        return self.descripcion[:60]


class Autorizacion(models.Model):
    """Firma de la líder o del director (D2). La imagen solo la ven esos perfiles y el administrador (D1)."""

    class Tipo(models.TextChoices):
        LIDER = "LIDER", "Líder de servicios"
        DIRECTOR = "DIRECTOR", "Director operativo"

    solicitud = models.ForeignKey(Solicitud, on_delete=models.PROTECT, related_name="autorizaciones")
    tipo = models.CharField(max_length=10, choices=Tipo.choices)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    # AUD-52: el nombre con que firmó. Vacío en firmas anteriores a este campo
    usuario_nombre = models.CharField(max_length=310, blank=True, default="", db_default="", editable=False)
    # La imagen vive en la base (D25, #156). Vacía solo en firmas anteriores cuyo archivo ya no estaba al migrarlas
    imagen_firma = models.ForeignKey(
        "auditoria.ImagenFirma", on_delete=models.PROTECT, null=True, blank=True, editable=False, related_name="+"
    )
    # Huella de la imagen al firmar: permite comprobar que la imagen no cambió (también queda en la bitácora)
    sha256 = models.CharField(max_length=64, blank=True)
    # AUD-16: lo que se firmó, tal como estaba (elementos con código, nombre y unidad; proyecto, cliente, datos
    # operativos) y la versión de la solicitud que vio quien firmó. Los PDF y Excel salen de aquí, así que un cambio
    # posterior en el catálogo o en el proyecto no cambia el documento firmado. Vacío en firmas anteriores a este
    # cambio: esos documentos dicen que usan los datos actuales (no se inventa el pasado).
    contenido = models.JSONField(null=True, blank=True, editable=False)
    contenido_sha256 = models.CharField(max_length=64, blank=True)
    version_firmada = models.PositiveIntegerField(null=True, blank=True)
    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["fecha"]

    def __str__(self):
        return f"{self.get_tipo_display()} – {self.solicitud}"

    @property
    def firmante(self):
        return nombre_al_firmar(self.usuario_nombre, self.usuario)


class AprobacionCliente(models.Model):
    solicitud = models.OneToOneField(Solicitud, on_delete=models.PROTECT, related_name="aprobacion_cliente")
    marcada_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    fecha = models.DateTimeField(auto_now_add=True)
    nota = models.TextField(blank=True)

    def __str__(self):
        return f"Aprobación del cliente – {self.solicitud}"


class Devolucion(models.Model):
    """'Devuelta para corrección' con su comentario (no es devolución de herramientas)."""

    solicitud = models.ForeignKey(Solicitud, on_delete=models.PROTECT, related_name="devoluciones")
    por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    comentario = models.TextField()
    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["fecha"]

    def __str__(self):
        return f"Devuelta – {self.solicitud}"
