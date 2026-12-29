"""Cómo se le nombra un elemento a una persona (AUD-112): por su nombre, no por su código.

Quien pide y quien recibe en la obra no conocen los códigos. El código solo se agrega cuando en la misma lista hay dos
elementos con el mismo nombre. En la bitácora, el catálogo y las tablas de los documentos el código sigue igual.
"""

from collections import Counter

ENTERO = "escribe un número entero, sin decimales"


def _igualar(nombre):
    return " ".join((nombre or "").split()).casefold()


def nombrar(filas):
    """`filas`: (clave, codigo, nombre). Devuelve {clave: "Tubo EMT"}, o "Tubo EMT (código 200)" si se repite."""
    filas = {clave: (codigo, nombre) for clave, codigo, nombre in filas}
    veces = Counter(_igualar(nombre) for _, nombre in filas.values())
    return {
        clave: f"{nombre} (código {codigo})" if veces[_igualar(nombre)] > 1 else nombre
        for clave, (codigo, nombre) in filas.items()
    }


def nombrar_materiales(materiales):
    return nombrar((m.pk, m.codigo, m.nombre) for m in materiales)


def nombrar_foto(elementos):
    """Los elementos de la foto de una versión (`contenido`), que ya son diccionarios."""
    return nombrar((e["material"], e["codigo"], e["nombre"]) for e in elementos)
