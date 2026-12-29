import os

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

CLAVE_DE_EJEMPLO = "Ilux2026*"


class Command(BaseCommand):
    help = "Cambia la clave de los usuarios de demostración. Lee la nueva clave de la variable SCM_CLAVE."

    def handle(self, *args, **opts):
        clave = os.environ.get("SCM_CLAVE", os.environ.get("ILUX_CLAVE", ""))
        if clave == CLAVE_DE_EJEMPLO:
            raise CommandError("Elige una clave distinta de la de ejemplo.")
        nombres = ("admin", "almacen", "lider", "director", "operativo")
        usuarios = list(get_user_model().objects.filter(username__in=nombres).order_by("username"))
        # Primero se revisa con todos (D33): si a uno no le sirve, no se cambia ninguna
        for u in usuarios or [None]:
            try:
                validate_password(clave, user=u)
            except ValidationError as exc:
                raise CommandError(" ".join(exc.messages)) from exc
        for u in usuarios:
            u.set_password(clave)
            u.save(update_fields=["password"])
            self.stdout.write(f"Clave actualizada para {u.username}.")
