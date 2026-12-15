"""La bitácora en el /admin (solo para el equipo, D19): se puede consultar, nunca editar ni borrar.

La consulta con filtros para el administrador de la empresa y Diana va dentro de la app (#54).
"""

from django.contrib import admin

from .models import Registro


@admin.register(Registro)
class RegistroAdmin(admin.ModelAdmin):
    list_display = ("fecha", "usuario_texto", "accion", "modelo", "objeto_texto", "ip")
    list_filter = ("accion", "modelo")
    search_fields = ("usuario_texto", "objeto_texto", "objeto_id", "detalle")
    date_hierarchy = "fecha"
    readonly_fields = [f.name for f in Registro._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
