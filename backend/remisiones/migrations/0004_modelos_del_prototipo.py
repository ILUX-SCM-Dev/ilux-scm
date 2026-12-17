"""El prototipo pasa a llamarse RemisionPrototipo e ItemRemisionPrototipo (plan v2): la remisión nueva (#40) toma
el nombre Remision. Solo cambian los nombres de las tablas y de las relaciones inversas; los datos no se tocan.
El prototipo se retira con #46."""

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

# PostgreSQL no renombra los índices ni las restricciones al renombrar la tabla. La remisión nueva (0005) crea
# los suyos con el mismo nombre que tendrían en "remisiones_remision": se renombran los viejos para que no choquen.
TABLAS = {
    "remisiones_remisionprototipo": ("remisiones_remision_", "remisiones_remisionprototipo_"),
    "remisiones_itemremisionprototipo": ("remisiones_itemremision_", "remisiones_itemremisionprototipo_"),
}


def _renombrar(apps, schema_editor, al_reves=False):
    if schema_editor.connection.vendor != "postgresql":
        return
    with schema_editor.connection.cursor() as c:
        for tabla, (viejo, nuevo) in TABLAS.items():
            if al_reves:
                viejo, nuevo = nuevo, viejo
            c.execute(
                "SELECT i.relname FROM pg_index x JOIN pg_class i ON i.oid = x.indexrelid "
                "JOIN pg_class t ON t.oid = x.indrelid WHERE t.relname = %s AND i.relname LIKE %s",
                [tabla, viejo + "%"],
            )
            indices = [r[0] for r in c.fetchall()]
            c.execute(
                "SELECT conname FROM pg_constraint WHERE conrelid = %s::regclass AND conname LIKE %s",
                [tabla, viejo + "%"],
            )
            restricciones = [r[0] for r in c.fetchall()]
            for nombre in restricciones:
                c.execute(
                    f'ALTER TABLE "{tabla}" RENAME CONSTRAINT "{nombre}" TO "{(nuevo + nombre[len(viejo):])[:63]}"'
                )
            for nombre in indices:
                # Un índice de una restricción única ya cambió de nombre con ella
                c.execute("SELECT 1 FROM pg_class WHERE relname = %s", [nombre])
                if c.fetchone():
                    c.execute(f'ALTER INDEX "{nombre}" RENAME TO "{(nuevo + nombre[len(viejo):])[:63]}"')


def _deshacer(apps, schema_editor):
    _renombrar(apps, schema_editor, al_reves=True)


class Migration(migrations.Migration):
    dependencies = [
        ("remisiones", "0003_proyecto_de_la_app_proyectos"),
        ("proyectos", "0003_version_y_nombres_sin_mayusculas"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RenameModel("Remision", "RemisionPrototipo"),
        migrations.RenameModel("ItemRemision", "ItemRemisionPrototipo"),
        migrations.RunPython(_renombrar, _deshacer),
        migrations.AlterField(
            model_name="remisionprototipo",
            name="proyecto",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="remisiones_prototipo",
                to="proyectos.proyecto",
            ),
        ),
        migrations.AlterField(
            model_name="remisionprototipo",
            name="entregada_por",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="remisiones_prototipo_entregadas",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AlterField(
            model_name="remisionprototipo",
            name="anulada_por",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="remisiones_prototipo_anuladas",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AlterField(
            model_name="remisionprototipo",
            name="recibida_por",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="remisiones_prototipo_recibidas",
                to="remisiones.empleado",
            ),
        ),
    ]
