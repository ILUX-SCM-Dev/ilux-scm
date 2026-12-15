"""La base misma rechaza UPDATE y DELETE sobre la bitácora (D26, #21).

Así ni un error de programación, ni el /admin, ni una consola de Django pueden cambiarla. Solo en PostgreSQL
(producción, CI y Docker Compose); en SQLite (demo) quedan las protecciones del modelo.
TRUNCATE no lo frena: lo usan las pruebas para limpiar y la app nunca lo ejecuta.
"""

from django.db import migrations

CREAR = """
CREATE OR REPLACE FUNCTION auditoria_solo_agregar() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'La bitácora solo admite agregar registros (%% no permitido)', TG_OP
        USING ERRCODE = 'insufficient_privilege';
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER auditoria_registro_solo_agregar
    BEFORE UPDATE OR DELETE ON auditoria_registro
    FOR EACH ROW EXECUTE FUNCTION auditoria_solo_agregar();
"""

QUITAR = """
DROP TRIGGER IF EXISTS auditoria_registro_solo_agregar ON auditoria_registro;
DROP FUNCTION IF EXISTS auditoria_solo_agregar();
"""


def crear(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(CREAR)


def quitar(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(QUITAR)


class Migration(migrations.Migration):
    dependencies = [("auditoria", "0001_registro")]

    operations = [migrations.RunPython(crear, quitar)]
