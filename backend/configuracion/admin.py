from django.contrib import admin

from .models import Consecutivo, Empresa, Unidad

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


@admin.register(Consecutivo)
class ConsecutivoAdmin(admin.ModelAdmin):
    """Solo lectura: el próximo número se fija desde la app, solo hacia adelante y con bitácora (#22)."""

    list_display = ["tipo", "anio", "ultimo"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
