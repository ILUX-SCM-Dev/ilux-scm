from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand

from catalogo.models import Material
from catalogo.services import importar
from cuentas.permisos import ADMIN, ALMACEN, DIRECTOR, LIDER, OPERATIVO, PERFILES, perfil_de
from proyectos.models import Cliente, Proyecto
from remisiones.models import Empleado

CLAVE_DEMO = "Ilux2026*"
USUARIOS_DEMO = [
    ("admin", ADMIN, "Administrador", "Demo"),
    ("almacen", ALMACEN, "Almacén", "Demo"),
    ("lider", LIDER, "Líder", "Demo"),
    ("director", DIRECTOR, "Director", "Demo"),
    ("operativo", OPERATIVO, "Operativo", "Demo"),
]

PROYECTOS = {
    "Cliente Demo Combustibles": ["Estación de servicio – La Estrella"],
    "Cliente Demo Energía": ["Mantenimiento subestación Sabaneta", "Sistema solar fotovoltaico – Planta Envigado"],
    "Cliente Demo Oficinas": ["Redes y cableado estructurado – Oficinas El Poblado"],
}
EMPLEADOS = [
    ("Carlos Andrés Restrepo", "1017000001"),
    ("Luis Fernando Zapata", "1017000002"),
    ("Andrés Felipe Gómez", "1017000003"),
    ("Jeniffer Correa", "43000004"),
]


class Command(BaseCommand):
    help = "Crea usuarios, proyectos y empleados de demostración y carga el catálogo si está vacío."

    def add_arguments(self, parser):
        parser.add_argument("--catalogo", default=str(Path(settings.BASE_DIR) / "data" / "BASE_DE_DATOS_MATERIAL.xls"))

    def handle(self, *args, catalogo, **opts):
        User = get_user_model()
        # Un usuario por perfil (#19) para probar los menús y permisos. Clave de ejemplo: cámbiala con fijar_claves
        for usuario, perfil, nombre, apellido in USUARIOS_DEMO:
            u = User.objects.filter(username=usuario).first()
            if u is None:
                crear = User.objects.create_superuser if usuario == "admin" else User.objects.create_user
                u = crear(usuario, f"{usuario}@ejemplo.local", CLAVE_DEMO, first_name=nombre, last_name=apellido)
                self.stdout.write(f"Usuario creado: {usuario} / {CLAVE_DEMO}  ({PERFILES[perfil]})")
            if perfil_de(u) is None:
                u.groups.add(Group.objects.get(name=perfil))
        # Clientes y proyectos de ejemplo, inventados: los reales los crea la líder en la app (D21)
        for cliente, proyectos in PROYECTOS.items():
            c, _ = Cliente.objects.get_or_create(nombre=cliente)
            for n in proyectos:
                Proyecto.objects.get_or_create(cliente=c, nombre=n)
        for nombre, cc in EMPLEADOS:
            Empleado.objects.get_or_create(cedula=cc, defaults={"nombre": nombre})
        if not Material.objects.exists():
            ruta = Path(catalogo)
            if ruta.exists():
                r = importar(ruta, ruta.name)
                self.stdout.write(f"Catálogo importado: {r['creados']} materiales.")
            else:
                self.stdout.write(
                    self.style.WARNING(f"No se encontró {ruta}: importa el catálogo con 'importar_catalogo'.")
                )
        self.stdout.write(self.style.SUCCESS("Datos de demostración listos."))
