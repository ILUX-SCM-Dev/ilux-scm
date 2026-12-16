from django.db import models

from configuracion.models import unidades


class Grupo(models.Model):
    nombre = models.CharField(max_length=80, unique=True)

    class Meta:
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class Material(models.Model):
    """Ítem del catálogo: material, herramienta o equipo."""

    class Tipo(models.TextChoices):
        MATERIAL = "MATERIAL", "Material"
        HERRAMIENTA = "HERRAMIENTA", "Herramienta"
        EQUIPO = "EQUIPO", "Equipo"

    # Texto, no número: hay códigos como "609009-1" o "H00001002"
    codigo = models.CharField(max_length=20, unique=True)
    nombre = models.CharField(max_length=255, db_index=True)
    grupo = models.ForeignKey(Grupo, on_delete=models.PROTECT, related_name="materiales")
    # Código de configuracion.Unidad (D13, #63): las unidades las define cada empresa, no el código
    unidad = models.CharField(max_length=10)
    tipo = models.CharField(max_length=12, choices=Tipo.choices, default=Tipo.MATERIAL)
    # Se desactiva en vez de borrar: las remisiones antiguas lo referencian
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]

    def __str__(self):
        return f"{self.codigo} - {self.nombre}"

    @property
    def admite_decimales(self):
        return unidades().get(self.unidad, {}).get("admite_decimales", False)

    @property
    def unidad_nombre(self):
        return unidades().get(self.unidad, {}).get("nombre", self.unidad)
