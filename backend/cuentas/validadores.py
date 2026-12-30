"""Regla de la contraseña propia del SCM (D33). Está en AUTH_PASSWORD_VALIDATORS: vale en la app y en los comandos."""

import unicodedata

from django.core.exceptions import ValidationError


def _plano(texto):
    """Sin mayúsculas, tildes, puntos ni espacios: «Ana María» y «ana.maria» son lo mismo."""
    sin_tildes = (c for c in unicodedata.normalize("NFKD", texto or "") if not unicodedata.combining(c))
    return "".join(c for c in sin_tildes if c != "." and not c.isspace()).casefold()


class NoEsElNombreValidator:
    """Rechaza solo la contraseña IGUAL al usuario, al nombre o al nombre completo. Que lo contenga sí se permite."""

    def validate(self, password, user=None):
        if user is None:
            return
        nombres = {_plano(n) for n in (user.get_username(), user.first_name, user.get_full_name())} - {""}
        if _plano(password) in nombres:
            raise ValidationError(
                "La contraseña no puede ser solo tu nombre o tu usuario. Agrégale algo más, por ejemplo un número.",
                code="es_el_nombre",
            )

    def get_help_text(self):
        return "La contraseña no puede ser igual a tu usuario ni a tu nombre."


# Los textos de Django dicen qué pasó, pero no cómo se arregla
QUE_HACER = {
    "password_too_short": "Es muy corta: escribe 10 caracteres o más.",
    "password_too_common": "Es de las más usadas y se adivina fácil. Agrégale otra palabra o un número.",
    "password_entirely_numeric": "Tiene solo números. Agrégale letras.",
}


def explicar(error):
    return [QUE_HACER.get(e.code) or e.messages[0] for e in error.error_list]
