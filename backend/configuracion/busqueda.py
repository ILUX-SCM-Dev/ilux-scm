"""Buscar sin que importen las tildes ni las mayúsculas (AUD-121). La única pieza para todas las búsquedas del servidor.

`campo__busca=texto` va donde iba `campo__icontains=texto`: «estacion» encuentra «Estación» y al revés. Sigue la misma
regla que `normalizar()` en `frontend/src/formato.js`, para que buscar con señal y sin señal dé lo mismo; los casos que
revisan las dos están en `frontend/src/pruebas/busqueda.json`.

Con varias palabras (AUD-136) se usa `en_alguno(texto, campos…)`: cada una tiene que estar en alguno de los campos, en
cualquier orden, como hace `coincide()` en el celular. «Operativo Demo» encuentra a quien tiene el nombre en un campo y
el apellido en otro.

La cuenta la hace PostgreSQL al buscar: no pide extensión ni migración, y los datos guardados no cambian. Es solo para
buscar: las reglas de duplicados siguen con `iexact`.
"""

import unicodedata

from django.db.models import CharField, Q, TextField, Transform
from django.db.models.lookups import Contains

MARCAS = "\u0300-\u036f"  # las tildes, la virgulilla de la ñ y la diéresis, ya separadas de su letra (NFD)


def normalizar(texto):
    """«Ñandú Válvula» -> «nandu valvula»"""
    letras = unicodedata.normalize("NFD", str(texto or ""))
    return "".join(c for c in letras if not "\u0300" <= c <= "\u036f").lower().strip()


class SinTildes(Transform):
    """La columna, normalizada por la base."""

    lookup_name = "sin_tildes"
    output_field = TextField()

    def as_sql(self, compiler, connection):
        sql, params = compiler.compile(self.lhs)
        return f"LOWER(REGEXP_REPLACE(NORMALIZE({sql}::text, NFD), '[{MARCAS}]', '', 'g'))", params


class Busca(Contains):
    """Contiene el texto. `Contains` ya escapa `%` y `_`: se buscan como están escritos."""

    def __init__(self, lhs, rhs):
        super().__init__(SinTildes(lhs), normalizar(rhs))


def en_alguno(texto, *campos, ademas=None):
    """Q: todas las palabras de `texto` aparecen, cada una en alguno de los `campos`. Sin texto, no filtra.

    `ademas(palabra)` devuelve otro Q que también vale para esa palabra, o None (por ejemplo, el número exacto)."""
    todas = Q()
    for palabra in dict.fromkeys((texto or "").split()):
        una = (ademas and ademas(palabra)) or Q()
        for campo in campos:
            una |= Q(**{f"{campo}__busca": palabra})
        todas &= una
    return todas


def instalar():
    for campo in (CharField, TextField):
        campo.register_lookup(SinTildes)
        campo.register_lookup(Busca, "busca")
