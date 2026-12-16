"""Fila única de la configuración y las unidades que ya usaba el catálogo del prototipo (#63).

Los valores son genéricos: los datos de cada empresa (nombre, logo, formato) los pone su administrador en la app.
"""

from django.db import migrations

UNIDADES = [
    ("UNIDAD", "Unidad", False),
    ("MT", "Metro", True),
    ("TR", "Tramo", False),
    ("KG", "Kilogramo", True),
    ("CANECA", "Caneca", False),
]


def crear(apps, schema_editor):
    Empresa = apps.get_model("configuracion", "Empresa")
    Unidad = apps.get_model("configuracion", "Unidad")
    Material = apps.get_model("catalogo", "Material")
    Empresa.objects.get_or_create(pk=1)
    for codigo, nombre, decimales in UNIDADES:
        Unidad.objects.get_or_create(codigo=codigo, defaults={"nombre": nombre, "admite_decimales": decimales})
    # Cualquier otra unidad que ya esté en el catálogo también queda registrada
    for codigo in Material.objects.values_list("unidad", flat=True).distinct():
        if codigo:
            Unidad.objects.get_or_create(codigo=codigo[:10], defaults={"nombre": codigo})


class Migration(migrations.Migration):
    dependencies = [("configuracion", "0001_empresa_y_unidades"), ("catalogo", "0001_initial")]

    operations = [migrations.RunPython(crear, migrations.RunPython.noop)]
