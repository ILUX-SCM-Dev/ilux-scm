"""El contador del prototipo pasa a configuracion.Consecutivo (#22)."""

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("remisiones", "0001_initial"),
        ("configuracion", "0004_numeros_del_prototipo"),  # primero se copia el último número a la serie nueva
    ]

    operations = [
        migrations.DeleteModel(
            name="Consecutivo",
        ),
    ]
