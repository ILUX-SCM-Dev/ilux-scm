from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError

from catalogo.models import Material
from catalogo.services import importar
from configuracion.management.commands.configurar_empresa import configurar, leer_datos
from cuentas.permisos import ADMIN, ALMACEN, DIRECTOR, LIDER, OPERATIVO, PERFILES, perfil_de
from proyectos.models import Cliente, Proyecto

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


class Command(BaseCommand):
    help = "Crea usuarios y proyectos de demostración y carga el catálogo si está vacío."

    def add_arguments(self, parser):
        parser.add_argument("--catalogo", default=str(Path(settings.BASE_DIR) / "data" / "BASE_DE_DATOS_MATERIAL.xls"))
        parser.add_argument(
            "--identidad",
            default=str(Path(settings.BASE_DIR) / "data"),
            help="Carpeta con empresa.json y logo.png. Solo se usan si la empresa no tiene nombre ni logo.",
        )

    def handle(self, *args, catalogo, identidad, **opts):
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
        self.poner_identidad(Path(identidad))
        # Clientes y proyectos de ejemplo, inventados: los reales los crea la líder en la app (D21)
        for cliente, proyectos in PROYECTOS.items():
            c, _ = Cliente.objects.get_or_create(nombre=cliente)
            for n in proyectos:
                Proyecto.objects.get_or_create(cliente=c, nombre=n)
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

    def poner_identidad(self, carpeta):
        """AUD-90: una base recién creada salía como «Mi empresa». Un archivo malo avisa, pero no frena el arranque."""
        datos, logo = carpeta / "empresa.json", carpeta / "logo.png"
        if not (datos.exists() and logo.exists()):
            return
        try:
            admin = get_user_model().objects.get(username="admin")
            if configurar(admin, leer_datos(datos), logo, solo_si_falta=True):
                self.stdout.write("Nombre y logo de la empresa puestos.")
        except CommandError as exc:
            self.stdout.write(self.style.WARNING(f"No se pudo poner la identidad de la empresa: {exc}"))
