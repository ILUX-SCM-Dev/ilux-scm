"""#156 (D25): la firma ya está en la base (migración 0004); se quita el campo del archivo. Los archivos que hubiera
en `MEDIA_ROOT` no se borran: se pueden revisar y eliminar a mano.

Primero el campo pasa a opcional, para que volver atrás lo recree vacío aun con filas en la tabla; la
imagen sigue en `imagen_firma`.
"""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("solicitudes", "0004_imagen_firma_en_la_base")]

    operations = [
        migrations.AlterField(
            model_name="autorizacion", name="imagen", field=models.FileField(blank=True, upload_to="autorizaciones/%Y/%m/")
        ),
        migrations.RemoveField(model_name="autorizacion", name="imagen"),
    ]
