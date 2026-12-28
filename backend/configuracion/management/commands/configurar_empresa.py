"""Pone el nombre, los datos y el logo de la empresa sin entrar a la app (AUD-90). Las reglas son las de la pantalla."""

import json
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management.base import BaseCommand, CommandError
from rest_framework.exceptions import ValidationError as ErrorDeDatos

from configuracion.api import EmpresaSerializer
from configuracion.servicios import aplicar_identidad

CAMPOS = [
    "nombre",
    "nit",
    "direccion",
    "telefono",
    "correo",
    "color_principal",
    *(f"formato_{doc}_{dato}" for doc in ("solicitud", "remision", "recepcion") for dato in ("codigo", "version")),
    *(f"formato_{doc}_vigencia" for doc in ("solicitud", "remision", "recepcion")),
]


def leer_datos(ruta):
    """Los datos del archivo, ya validados. Una clave desconocida es un error: casi siempre es una mal escrita."""
    try:
        datos = json.loads(Path(ruta).read_text(encoding="utf-8-sig"))
    except OSError as exc:
        raise CommandError(f"No se pudo leer {ruta}.") from exc
    except ValueError as exc:
        raise CommandError(f"{ruta} no es un JSON válido: {exc}") from exc
    if not isinstance(datos, dict):
        raise CommandError(f"{ruta} debe tener los datos entre llaves, como el ejemplo.")
    return datos


def validar(datos):
    sobran = sorted(set(datos) - set(CAMPOS))
    if sobran:
        raise CommandError("No se reconoce: " + ", ".join(sobran) + ". Se puede usar: " + ", ".join(CAMPOS) + ".")
    s = EmpresaSerializer(data=datos, partial=True)
    try:
        s.is_valid(raise_exception=True)
    except ErrorDeDatos as exc:
        raise CommandError("; ".join(f"{k}: {' '.join(map(str, v))}" for k, v in exc.detail.items())) from exc
    return s.validated_data


def configurar(usuario, datos, logo=None, solo_si_falta=False):
    """Lo comparten este comando y `cargar_demo`. Los errores salen como CommandError, en español."""
    datos = validar(datos)
    try:
        if logo is None:
            return aplicar_identidad(usuario, datos, solo_si_falta=solo_si_falta)
        with open(logo, "rb") as archivo:
            return aplicar_identidad(usuario, datos, archivo, solo_si_falta=solo_si_falta)
    except OSError as exc:
        raise CommandError(f"No se pudo leer el logo: {logo}") from exc
    except PermissionDenied as exc:
        raise CommandError(f"{usuario} no es administrador.") from exc
    except ValidationError as exc:
        raise CommandError(" ".join(exc.messages)) from exc


class Command(BaseCommand):
    help = "Pone el nombre, los datos y el logo de la empresa. Queda en la bitácora a nombre de --usuario."

    def add_arguments(self, parser):
        parser.add_argument("archivo", nargs="?", help="JSON con los datos (docs/operacion/ejemplos/empresa.json).")
        parser.add_argument("--usuario", required=True, help="Administrador que hace el cambio.")
        parser.add_argument("--logo", help="Ruta del logo: PNG o JPEG de hasta 512 KB.")
        for c in CAMPOS:
            parser.add_argument("--" + ("color" if c == "color_principal" else c.replace("_", "-")), dest=c)

    def handle(self, *args, archivo, usuario, logo, **opts):
        datos = leer_datos(archivo) if archivo else {}
        datos.update({c: opts[c] for c in CAMPOS if opts.get(c) is not None})
        if not datos and not logo:
            raise CommandError("Di qué cambiar: un archivo, --nombre, --logo… Con --help salen todas las opciones.")
        u = get_user_model().objects.filter(username=usuario, is_active=True).first()
        if u is None:
            raise CommandError(f"No hay un usuario activo «{usuario}».")
        cambio = configurar(u, datos, logo)
        self.stdout.write(self.style.SUCCESS("Empresa configurada." if cambio else "Ya estaba así: no cambió nada."))
