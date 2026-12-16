from django.contrib import admin

from .models import Empresa, Unidad

# Solo para el equipo (D19). La empresa lo cambia desde la app, donde queda en la bitácora.


@admin.register(Empresa)
class EmpresaAdmin(admin.ModelAdmin):
    exclude = ["logo"]
    readonly_fields = ["version", "actualizada_en"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Unidad)
class UnidadAdmin(admin.ModelAdmin):
    list_display = ["codigo", "nombre", "admite_decimales", "activa"]

    def has_delete_permission(self, request, obj=None):
        return False
