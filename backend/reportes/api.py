"""Exportación completa (#67). Solo el administrador; queda en la bitácora."""

from django.http import HttpResponse
from django.utils import timezone
from rest_framework.views import APIView

from auditoria.models import Registro
from auditoria.servicios import registrar
from cuentas.permisos import Puede

from .exportar import exportar_todo

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class ExportarView(APIView):
    permission_classes = [Puede("exportar.todo")]

    def get(self, request):
        contenido = exportar_todo()
        registrar(Registro.Accion.CREAR, detalle="Exportación completa de los datos", request=request)
        resp = HttpResponse(contenido, content_type=XLSX)
        resp["Content-Disposition"] = f'attachment; filename="SCM_exportacion_{timezone.localdate():%Y-%m-%d}.xlsx"'
        return resp
