"""Los proyectos del prototipo (remisiones.Proyecto) pasan a esta app con el MISMO id (#65): así las remisiones que
ya existen siguen apuntando a su proyecto. Quedan con un cliente genérico que la líder corrige en el panel."""

from django.db import connection, migrations
from django.core.management.color import no_style

CLIENTE_GENERICO = "Sin cliente asignado"


def copiar(apps, schema_editor):
    Viejo = apps.get_model("remisiones", "Proyecto")
    Proyecto = apps.get_model("proyectos", "Proyecto")
    Cliente = apps.get_model("proyectos", "Cliente")
    viejos = list(Viejo.objects.all())
    if not viejos:
        return
    cliente, _ = Cliente.objects.get_or_create(nombre=CLIENTE_GENERICO)
    for p in viejos:
        Proyecto.objects.update_or_create(
            pk=p.pk, defaults={"nombre": p.nombre, "cliente": cliente, "archivado": not p.activo}
        )
    # Se insertaron ids a mano: la secuencia de PostgreSQL sigue después del mayor
    with connection.cursor() as c:
        for sql in connection.ops.sequence_reset_sql(no_style(), [Proyecto]):
            c.execute(sql)


class Migration(migrations.Migration):
    dependencies = [("proyectos", "0001_proyectos_y_clientes"), ("remisiones", "0002_quitar_consecutivo_viejo")]

    operations = [migrations.RunPython(copiar, migrations.RunPython.noop)]
