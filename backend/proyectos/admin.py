from django.contrib import admin

from .models import Cliente, Proyecto


@admin.register(Cliente)
class ClienteAdmin(admin.ModelAdmin):
    list_display = ["nombre", "nit", "archivado"]
    search_fields = ["nombre", "nit"]


@admin.register(Proyecto)
class ProyectoAdmin(admin.ModelAdmin):
    list_display = ["nombre", "codigo", "cliente", "archivado"]
    list_filter = ["archivado"]
    search_fields = ["nombre", "codigo", "cliente__nombre"]
