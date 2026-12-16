from django.contrib import admin

from .models import Notificacion


@admin.register(Notificacion)
class NotificacionAdmin(admin.ModelAdmin):
    list_display = ["tipo", "objeto_id", "destinatario", "creada", "leida_en"]
    list_filter = ["tipo"]
