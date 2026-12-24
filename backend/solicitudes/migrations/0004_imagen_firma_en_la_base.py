"""#156 (D25): la firma pasa del disco a la base. Primero se agrega el enlace a `auditoria.ImagenFirma` y se copian
las imágenes existentes, comprobando su huella (`auditoria.firmas`); la migración siguiente quita el archivo.

Volver atrás deja el enlace sin efecto: las imágenes copiadas siguen en la base (solo se agregan) y los archivos
nunca se borraron del disco.
"""

import django.db.models.deletion
from django.db import migrations, models

from auditoria.firmas import copiar_a_la_base


def copiar(apps, schema_editor):
    copiar_a_la_base(apps.get_model("solicitudes", "Autorizacion"), apps.get_model("auditoria", "ImagenFirma"), "imagen", "sha256")


class Migration(migrations.Migration):
    dependencies = [("solicitudes", "0003_contenido_firmado"), ("auditoria", "0003_imagen_firma")]

    operations = [
        migrations.AddField(
            model_name="autorizacion",
            name="imagen_firma",
            field=models.ForeignKey(
                blank=True,
                editable=False,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                to="auditoria.imagenfirma",
            ),
        ),
        migrations.RunPython(copiar, migrations.RunPython.noop),
    ]
