"""Copia a la base las firmas que estaban en el disco (#156, D25). La usan las migraciones de `solicitudes` y
`recepcion` con sus modelos históricos; por eso recibe los modelos y no los importa.

Cada imagen se copia solo si su huella coincide con la que se guardó al firmar. Si el archivo ya no está, o su
huella no coincide, la firma queda sin imagen (los documentos dicen «imagen de la firma no disponible») y la
migración lo cuenta en el log. Los archivos del disco no se borran.
"""

import hashlib
import logging

log = logging.getLogger("scm.firmas")


def copiar_a_la_base(Modelo, ImagenFirma, campo_archivo, campo_huella):
    cuenta = {"copiadas": 0, "sin_archivo": 0, "huella_distinta": 0}
    for obj in Modelo.objects.filter(imagen_firma__isnull=True).order_by("pk").iterator():
        archivo = getattr(obj, campo_archivo)
        if not archivo or not archivo.name:
            cuenta["sin_archivo"] += 1
            continue
        try:
            with archivo.open("rb") as f:
                png = f.read()
        except OSError:
            cuenta["sin_archivo"] += 1
            continue
        huella = hashlib.sha256(png).hexdigest()
        esperada = getattr(obj, campo_huella)
        if esperada and esperada != huella:
            cuenta["huella_distinta"] += 1
            continue
        imagen = ImagenFirma.objects.create(png=png, sha256=huella)
        Modelo.objects.filter(pk=obj.pk).update(imagen_firma=imagen)
        cuenta["copiadas"] += 1
    if any(cuenta.values()):
        nivel = logging.WARNING if cuenta["sin_archivo"] or cuenta["huella_distinta"] else logging.INFO
        log.log(
            nivel,
            "Firmas de %s pasadas a la base: %s copiadas; sin imagen: %s sin archivo y %s con otra huella",
            Modelo._meta.label,
            cuenta["copiadas"],
            cuenta["sin_archivo"],
            cuenta["huella_distinta"],
        )
    return cuenta
