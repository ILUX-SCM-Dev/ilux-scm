"""Tabla de las imágenes de firmas (#156, D25): en la base, no en el disco, y solo se agrega.

Como la bitácora (0002), en PostgreSQL un trigger rechaza UPDATE y DELETE venga de donde venga. En SQLite (demo)
quedan las protecciones del modelo. TRUNCATE no lo frena: lo usan las pruebas para limpiar y la app nunca lo ejecuta.
"""

from django.db import migrations, models

CREAR = """
CREATE OR REPLACE FUNCTION auditoria_firma_solo_agregar() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'La imagen de una firma no se puede modificar ni borrar (%% no permitido)', TG_OP
        USING ERRCODE = 'insufficient_privilege';
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER auditoria_imagenfirma_solo_agregar
    BEFORE UPDATE OR DELETE ON auditoria_imagenfirma
    FOR EACH ROW EXECUTE FUNCTION auditoria_firma_solo_agregar();
"""

QUITAR = """
DROP TRIGGER IF EXISTS auditoria_imagenfirma_solo_agregar ON auditoria_imagenfirma;
DROP FUNCTION IF EXISTS auditoria_firma_solo_agregar();
"""


def crear(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(CREAR)


def quitar(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(QUITAR)


class Migration(migrations.Migration):
    dependencies = [("auditoria", "0002_solo_agregar")]

    operations = [
        migrations.CreateModel(
            name="ImagenFirma",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("png", models.BinaryField()),
                ("sha256", models.CharField(editable=False, max_length=64)),
                ("creada_en", models.DateTimeField(auto_now_add=True)),
            ],
            options={"verbose_name": "imagen de firma", "verbose_name_plural": "imágenes de firmas"},
        ),
        migrations.RunPython(crear, quitar),
    ]
