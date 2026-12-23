"""`manage.py diagnosticar_firmas`: qué firmas tienen su imagen y cuáles no, y por qué (AUD-58). Solo lee."""

from collections import Counter

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from auditoria.integridad import ALTERADA, BIEN, QUE_ES, diagnosticar


class Command(BaseCommand):
    help = "Dice qué firmas no tienen imagen, o la tienen alterada. No cambia nada."

    def add_arguments(self, parser):
        parser.add_argument("--carpeta", default=settings.MEDIA_ROOT, help="dónde buscar los archivos anteriores")

    def handle(self, *args, carpeta, **kw):
        cuenta, detalle = Counter(), []
        for tipo, pk, estado, ruta in diagnosticar(carpeta):
            cuenta[tipo, estado] += 1
            if estado != BIEN:
                detalle.append(f"  {tipo} {pk}: {QUE_ES[estado]}" + (f" ({ruta})" if ruta else ""))
        if not cuenta:
            self.stdout.write("No hay firmas en esta base.")
            return
        for (tipo, estado), n in sorted(cuenta.items()):
            self.stdout.write(f"{tipo}: {n} · {QUE_ES[estado]}")
        if detalle:
            self.stdout.write("\nPor revisar:")
            self.stdout.write("\n".join(detalle))
        alteradas = sum(n for (_, estado), n in cuenta.items() if estado == ALTERADA)
        if alteradas:
            raise CommandError(f"{alteradas} firma(s) con la imagen alterada: compáralas con la bitácora.")
