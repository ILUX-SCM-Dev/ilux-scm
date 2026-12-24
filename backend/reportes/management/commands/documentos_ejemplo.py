"""Descarga por la API los documentos de los escenarios de `datos_sinteticos`: PDF y Excel de solicitudes, remisiones y
recepciones, y el consolidado. Sirve para revisarlos a la vista y mostrárselos a la empresa. Datos inventados; quedan en
`artefactos/`, fuera de git.

    export SCM_URL_PUBLICA=https://scm.ejemplo.com                               # la dirección que llevan los QR
    python manage.py datos_sinteticos --salida ../artefactos/escenarios.json     # en una base recién migrada
    python manage.py documentos_ejemplo --escenarios ../artefactos/escenarios.json --carpeta ../artefactos/documentos
"""

import json
import shutil
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.test import Client
from django.utils import timezone

# Los nombres de datos_sinteticos que, seguidos de la versión, no se entenderían
OTRO = {"remision_v1": "remision_generada", "remision_v2": "remision_modificada"}
# Solicitudes que valen la pena como documento; de las demás escenas interesa la remisión o la recepción
SOLICITUDES = ("solicitud_autorizada", "solicitud_cotizacion", "solicitud_cancelada", "documento_200_materiales")


class Command(BaseCommand):
    help = "Guarda en una carpeta y en un ZIP los documentos de los escenarios de ejemplo (solo desarrollo)."

    def add_arguments(self, parser):
        parser.add_argument("--escenarios", required=True, help="El JSON que dejó datos_sinteticos.")
        parser.add_argument("--carpeta", required=True, help="Dónde guardarlos. También deja <carpeta>.zip.")

    def handle(self, *args, escenarios, carpeta, **opts):
        if not settings.DEBUG:
            raise CommandError("Solo corre en desarrollo: nunca en producción.")
        self.carpeta = Path(carpeta)
        self.carpeta.mkdir(parents=True, exist_ok=True)
        if any(self.carpeta.iterdir()):
            raise CommandError(f"{self.carpeta} no está vacía. Bórrala o elige otra.")
        self.cliente = Client(HTTP_HOST="localhost")
        # La líder ve las firmas de las solicitudes y todas las remisiones
        self.cliente.force_login(get_user_model().objects.get(username="lider"))
        self.n = 0
        for nombre, d in json.loads(Path(escenarios).read_text(encoding="utf-8")).items():
            if nombre in SOLICITUDES:
                self.bajar(f"/api/solicitudes/{d['solicitud']}", nombre)
            if "remision" in d and not nombre.startswith("relleno"):
                que = OTRO.get(nombre, nombre if nombre.startswith("remision") else f"{nombre}_remision")
                self.bajar(f"/api/despachos/{d['remision']}", f"{que}_v{d['version_vigente']}")
                for v in range(1, d["version_vigente"]):
                    self.bajar(f"/api/despachos/{d['remision']}", f"{que}_v{v}", f"?version={v}")
            if "recepcion" in d and not nombre.startswith("relleno"):
                self.bajar(f"/api/recepciones/{d['recepcion']}", f"{nombre}_soporte")
        hoy = timezone.localdate()
        self.guardar(f"/api/reportes/consolidado/?desde={hoy - timedelta(days=30)}&hasta={hoy}", "consolidado.xlsx")
        shutil.make_archive(str(self.carpeta), "zip", self.carpeta)
        self.stdout.write(self.style.SUCCESS(f"{self.n} documentos en {self.carpeta} y en {self.carpeta}.zip"))

    def bajar(self, ruta, nombre, version=""):
        self.guardar(f"{ruta}/pdf/{version}", nombre + ".pdf")
        self.guardar(f"{ruta}/excel/{version}", nombre + ".xlsx")

    def guardar(self, ruta, nombre):
        r = self.cliente.get(ruta)
        if r.status_code != 200:
            raise CommandError(f"{ruta} respondió {r.status_code}: {r.content[:200]!r}")
        (self.carpeta / nombre).write_bytes(r.getvalue() if r.streaming else r.content)
        self.n += 1
