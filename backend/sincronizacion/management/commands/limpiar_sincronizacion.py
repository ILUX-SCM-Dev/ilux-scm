"""Borra las respuestas guardadas de la cola con más de 30 días (#25) y las notificaciones leídas con más de 90 (#66).
Se programa una vez al día en producción."""

from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from notificaciones.models import Notificacion
from sincronizacion.models import AccionSincronizada


class Command(BaseCommand):
    help = "Borra las acciones sincronizadas de más de N días (30 por defecto)."

    def add_arguments(self, parser):
        parser.add_argument("--dias", type=int, default=30)

    def handle(self, *args, dias, **kwargs):
        limite = timezone.now() - timedelta(days=dias)
        n, _ = AccionSincronizada.objects.filter(recibida_en__lt=limite).delete()
        self.stdout.write(f"{n} acciones borradas (anteriores a {limite:%Y-%m-%d}).")
        viejas = timezone.now() - timedelta(days=90)
        m, _ = Notificacion.objects.filter(leida_en__lt=viejas).delete()
        self.stdout.write(f"{m} notificaciones leídas borradas (anteriores a {viejas:%Y-%m-%d}).")
