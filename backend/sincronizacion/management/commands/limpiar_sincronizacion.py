"""Borra las respuestas guardadas de la cola con más de 30 días (#25). Se programa una vez al día en producción."""

from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from sincronizacion.models import AccionSincronizada


class Command(BaseCommand):
    help = "Borra las acciones sincronizadas de más de N días (30 por defecto)."

    def add_arguments(self, parser):
        parser.add_argument("--dias", type=int, default=30)

    def handle(self, *args, dias, **kwargs):
        limite = timezone.now() - timedelta(days=dias)
        n, _ = AccionSincronizada.objects.filter(recibida_en__lt=limite).delete()
        self.stdout.write(f"{n} acciones borradas (anteriores a {limite:%Y-%m-%d}).")
