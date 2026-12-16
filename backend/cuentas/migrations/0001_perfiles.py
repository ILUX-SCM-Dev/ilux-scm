"""Crea los cinco perfiles como grupos de Django (#19) y ubica a los usuarios que ya existían.

Usuarios del prototipo: los administradores (is_staff o superusuario) quedan como Administrador y los demás como
Almacén, que es lo que hacían en el prototipo (crear y firmar remisiones). El panel de usuarios (#20) los ajusta.
"""

from django.db import migrations

PERFILES = ["OPERATIVO", "ALMACEN", "LIDER", "DIRECTOR", "ADMIN"]


def crear(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    User = apps.get_model("auth", "User")
    grupos = {n: Group.objects.get_or_create(name=n)[0] for n in PERFILES}
    for u in User.objects.all():
        if u.groups.filter(name__in=PERFILES).exists():
            continue
        u.groups.add(grupos["ADMIN"] if (u.is_staff or u.is_superuser) else grupos["ALMACEN"])


def quitar(apps, schema_editor):
    apps.get_model("auth", "Group").objects.filter(name__in=PERFILES).delete()


class Migration(migrations.Migration):
    dependencies = [("auth", "0012_alter_user_first_name_max_length")]

    operations = [migrations.RunPython(crear, quitar)]
