"""Lo que llega en el cuerpo de una petición se revisa una sola vez, antes de llegar a las vistas (AUD-69)."""

from rest_framework.exceptions import ParseError
from rest_framework.parsers import JSONParser


def _tiene_nulos(valor):
    if isinstance(valor, str):
        return "\x00" in valor
    if isinstance(valor, dict):
        return any(_tiene_nulos(v) for par in valor.items() for v in par)
    return isinstance(valor, list) and any(_tiene_nulos(v) for v in valor)


class ObjetoJson(JSONParser):
    """Todas las rutas reciben un objeto y leen sus campos por nombre: una lista o un texto suelto daban 500. Tampoco
    entra el carácter nulo, que PostgreSQL no guarda."""

    def parse(self, stream, media_type=None, parser_context=None):
        datos = super().parse(stream, media_type, parser_context)
        if not isinstance(datos, dict):
            raise ParseError("Se esperaba un objeto JSON.")
        if _tiene_nulos(datos):
            raise ParseError("El texto trae un carácter que no se puede guardar.")
        return datos
