"""Pasa el último número de remisión del prototipo a la nueva serie (#22): ningún número ya entregado se repite."""

from django.db import migrations
from django.db.models import Max


def copiar(apps, schema_editor):
    Consecutivo = apps.get_model("configuracion", "Consecutivo")
    Viejo = apps.get_model("remisiones", "Consecutivo")
    Remision = apps.get_model("remisiones", "Remision")
    ultimo = max(
        Viejo.objects.aggregate(m=Max("ultimo"))["m"] or 0,
        Remision.objects.aggregate(m=Max("numero"))["m"] or 0,
    )
    fila, _ = Consecutivo.objects.get_or_create(tipo="REMISION", anio=0)
    if ultimo > fila.ultimo:
        fila.ultimo = ultimo
        fila.save()


class Migration(migrations.Migration):
    dependencies = [("configuracion", "0003_consecutivos"), ("remisiones", "0001_initial")]

    operations = [migrations.RunPython(copiar, migrations.RunPython.noop)]
