from django.contrib import admin

from .models import Solicitud


@admin.register(Solicitud)
class SolicitudAdmin(admin.ModelAdmin):
    """Solo consulta: los estados cambian en la capa de servicios (D23)."""

    list_display = ["__str__", "estado", "proyecto", "solicitante", "creada_en"]
    list_filter = ["estado"]
    search_fields = ["numero", "proyecto__nombre"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
