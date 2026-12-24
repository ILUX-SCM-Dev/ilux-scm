"""Comprobar las firmas guardadas (AUD-58). Solo lee: ni la base ni el disco cambian."""

import hashlib
from pathlib import Path

BIEN = "con_imagen"
ALTERADA = "imagen_alterada"
EN_DISCO = "sin_imagen_archivo_en_disco"
PERDIDA = "sin_imagen_archivo_no_esta"
SIN_CARPETA = "sin_imagen_no_hay_carpeta"
SIN_HUELLA = "sin_imagen_ni_huella"

QUE_ES = {
    BIEN: "Con su imagen, y la huella coincide",
    ALTERADA: "ALTERADA: la imagen no es la que se firmó",
    EN_DISCO: "Sin imagen en la base, pero el archivo original sigue en la carpeta de archivos",
    PERDIDA: "Sin imagen: el archivo original no está en la carpeta de archivos",
    SIN_CARPETA: "Sin imagen: no hay carpeta de archivos donde buscarla",
    SIN_HUELLA: "Sin imagen ni huella: no hay cómo buscarla",
}


def huella(contenido):
    return hashlib.sha256(bytes(contenido)).hexdigest()


def firmas():
    """(modelo, campo de la huella) de cada tabla que guarda una firma."""
    from recepcion.models import Recepcion
    from solicitudes.models import Autorizacion

    return [("Autorización", Autorizacion, "sha256"), ("Recepción", Recepcion, "firma_sha256")]


def _archivos(carpeta):
    """{huella: ruta} de las imágenes que quedaron en el disco del servidor (antes del #156)."""
    return {huella(p.read_bytes()): p for p in Path(carpeta).rglob("*.png") if p.is_file()}


def diagnosticar(carpeta):
    """Una fila por firma: (tipo, id, estado, archivo). `carpeta` es la de archivos del servidor; puede no existir."""
    hay_carpeta = Path(carpeta).is_dir()
    en_disco = None
    for tipo, Modelo, campo in firmas():
        filas = Modelo.objects.order_by("pk").values_list("pk", campo, "imagen_firma__png", "imagen_firma__sha256")
        for pk, esperada, png, guardada in filas.iterator(chunk_size=500):
            ruta = None
            if png is not None:
                real = huella(png)
                # Las firmas anteriores al #34 no guardaron su huella: se compara solo con la de la imagen
                estado = BIEN if real == guardada and esperada in ("", real) else ALTERADA
            elif not esperada:
                estado = SIN_HUELLA
            elif not hay_carpeta:
                estado = SIN_CARPETA
            else:
                en_disco = _archivos(carpeta) if en_disco is None else en_disco
                ruta = en_disco.get(esperada)
                estado = EN_DISCO if ruta else PERDIDA
            yield tipo, pk, estado, ruta
