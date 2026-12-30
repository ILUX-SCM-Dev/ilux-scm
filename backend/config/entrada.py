"""Lo que llega en el cuerpo de una petición se revisa una sola vez, antes de llegar a las vistas (AUD-69)."""

import re

from rest_framework.exceptions import ParseError
from rest_framework.parsers import JSONParser

# AUD-130: caracteres que no se ven y que Excel no admite. Llegan al pegar de Word o de un PDF: `\x0b` es su salto de
# línea (Mayús+Entrar). Tabulador y saltos de línea normales se quedan
INVISIBLES = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")
CLAVES = {"password", "actual", "nueva"}  # una contraseña se compara tal como se escribió


def sin_invisibles(texto):
    return INVISIBLES.sub(" ", texto.replace("\x0b", "\n"))


def _limpio(valor):
    if isinstance(valor, str):
        return sin_invisibles(valor)
    if isinstance(valor, dict):
        return {k: v if k in CLAVES else _limpio(v) for k, v in valor.items()}
    return [_limpio(v) for v in valor] if isinstance(valor, list) else valor


def _tiene_nulos(valor):
    if isinstance(valor, str):
        return "\x00" in valor
    if isinstance(valor, dict):
        return any(_tiene_nulos(v) for par in valor.items() for v in par)
    return isinstance(valor, list) and any(_tiene_nulos(v) for v in valor)


class ObjetoJson(JSONParser):
    """Todas las rutas reciben un objeto y leen sus campos por nombre: una lista o un texto suelto daban 500. Tampoco
    entra el carácter nulo, que PostgreSQL no guarda. Los demás caracteres invisibles se cambian (AUD-130)."""

    def parse(self, stream, media_type=None, parser_context=None):
        datos = super().parse(stream, media_type, parser_context)
        if not isinstance(datos, dict):
            raise ParseError("Se esperaba un objeto JSON.")
        if _tiene_nulos(datos):
            raise ParseError("El texto trae un carácter que no se puede guardar.")
        return _limpio(datos)
