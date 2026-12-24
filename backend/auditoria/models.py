"""Bitácora de auditoría (§12, D26, #21).

Solo se agrega: ni la app ni el /admin pueden modificar o borrar un registro. Lo hacen cumplir tres capas:
el modelo (save y delete), el QuerySet (update y delete masivos) y, en PostgreSQL, un trigger en la base
(migración 0002) que rechaza UPDATE y DELETE venga de donde venga.
"""

import hashlib

from django.conf import settings
from django.db import models


class BitacoraInmutable(Exception):
    """Se intentó modificar o borrar un registro de la bitácora."""


class RegistroQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise BitacoraInmutable("La bitácora no se puede modificar.")

    def delete(self):
        raise BitacoraInmutable("La bitácora no se puede borrar.")


class Registro(models.Model):
    class Accion(models.TextChoices):
        CREAR = "CREAR", "Creó"
        MODIFICAR = "MODIFICAR", "Modificó"
        ELIMINAR = "ELIMINAR", "Eliminó"
        CAMBIAR_ESTADO = "CAMBIAR_ESTADO", "Cambió el estado"
        APROBAR = "APROBAR", "Aprobó"
        FIRMAR = "FIRMAR", "Firmó"
        GENERAR = "GENERAR", "Generó"
        DESPACHAR = "DESPACHAR", "Despachó"
        RECIBIR = "RECIBIR", "Recibió"
        ANULAR = "ANULAR", "Anuló"
        DEVOLVER = "DEVOLVER", "Devolvió"
        IMPORTAR = "IMPORTAR", "Importó"
        CONFIGURAR = "CONFIGURAR", "Cambió la configuración"
        INICIAR_SESION = "INICIAR_SESION", "Inició sesión"
        CERRAR_SESION = "CERRAR_SESION", "Cerró sesión"
        INICIO_FALLIDO = "INICIO_FALLIDO", "Intento fallido de inicio de sesión"
        BLOQUEO = "BLOQUEO", "Usuario bloqueado por intentos fallidos"

    fecha = models.DateTimeField(auto_now_add=True, db_index=True)
    # Hora real del celular cuando la acción se hizo sin señal (D11); `fecha` es la hora en que llegó al servidor
    fecha_dispositivo = models.DateTimeField(null=True, blank=True)
    # Null cuando lo hace el sistema o cuando quien intenta entrar no tiene usuario
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    # Texto tal como se escribió (por ejemplo en un intento fallido con un usuario que no existe)
    usuario_texto = models.CharField(max_length=150, blank=True)
    accion = models.CharField(max_length=20, choices=Accion.choices)
    modelo = models.CharField(max_length=100, blank=True, help_text="app.Modelo, por ejemplo remisiones.Remision")
    objeto_id = models.CharField(max_length=64, blank=True)
    objeto_texto = models.CharField(max_length=255, blank=True, help_text="Cómo se veía el objeto: número, nombre")
    # {"campo": [antes, despues]}; para CREAR solo el valor nuevo, para ELIMINAR solo el anterior
    cambios = models.JSONField(default=dict, blank=True)
    detalle = models.TextField(blank=True, help_text="Motivo o explicación, si la acción la pide")
    ip = models.GenericIPAddressField(null=True, blank=True)
    dispositivo = models.CharField(max_length=255, blank=True, help_text="User-Agent recortado")

    objects = RegistroQuerySet.as_manager()

    class Meta:
        ordering = ["-fecha", "-id"]
        indexes = [models.Index(fields=["modelo", "objeto_id"]), models.Index(fields=["usuario", "fecha"])]
        verbose_name = "registro de la bitácora"
        verbose_name_plural = "bitácora"

    def __str__(self):
        quien = self.usuario_texto or "sistema"
        return f"{self.fecha:%Y-%m-%d %H:%M} · {quien} · {self.get_accion_display()} {self.objeto_texto}".strip()

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise BitacoraInmutable("La bitácora no se puede modificar.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise BitacoraInmutable("La bitácora no se puede borrar.")


class FirmaInmutable(Exception):
    """Se intentó modificar o borrar la imagen de una firma."""


class ImagenFirmaQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise FirmaInmutable("La imagen de una firma no se puede modificar.")

    def delete(self):
        raise FirmaInmutable("La imagen de una firma no se puede borrar.")


class ImagenFirma(models.Model):
    """La imagen PNG de una firma, guardada en la base (D25, #156): nada permanente en el disco del servidor.

    Tabla aparte (`docs/diseno/06`) para que las filas de autorizaciones y recepciones no carguen los bytes. Como la
    bitácora, solo se agrega: el modelo, el QuerySet y, en PostgreSQL, un trigger (migración 0003) impiden
    modificarla o borrarla. La usan `solicitudes.Autorizacion` y `recepcion.Recepcion`.
    """

    png = models.BinaryField(editable=False)
    sha256 = models.CharField(max_length=64, editable=False)
    creada_en = models.DateTimeField(auto_now_add=True)

    objects = ImagenFirmaQuerySet.as_manager()

    class Meta:
        verbose_name = "imagen de firma"
        verbose_name_plural = "imágenes de firmas"

    def __str__(self):
        return f"Firma {self.sha256[:12]}"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise FirmaInmutable("La imagen de una firma no se puede modificar.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise FirmaInmutable("La imagen de una firma no se puede borrar.")

    @classmethod
    def guardar(cls, png):
        """Crea la imagen con su huella SHA-256. `png` ya viene validado por la API."""
        return cls.objects.create(png=png, sha256=hashlib.sha256(png).hexdigest())
