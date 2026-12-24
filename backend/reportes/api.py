"""Exportación completa (#67, solo el administrador) y Excel consolidado con filtros (#53). Quedan en la bitácora."""

from django.http import HttpResponse
from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from auditoria.models import Registro
from auditoria.servicios import registrar
from cuentas.permisos import Puede

from . import consolidado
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


class ListaDeTexto(serializers.CharField):
    """ "a,b,c" → ["a", "b", "c"] (o la lista que llegue repetida en la URL)."""

    def to_internal_value(self, data):
        return [x.strip() for x in super().to_internal_value(data).split(",") if x.strip()]


class FiltrosConsolidado(serializers.Serializer):
    desde = serializers.DateField(required=False)
    hasta = serializers.DateField(required=False)
    proyecto = serializers.IntegerField(required=False, min_value=1)
    cliente = serializers.IntegerField(required=False, min_value=1)
    solicitante = serializers.IntegerField(required=False, min_value=1)
    receptor = serializers.IntegerField(required=False, min_value=1)
    conductor = serializers.CharField(required=False, allow_blank=True, max_length=150)
    servicio = serializers.IntegerField(required=False, min_value=1)
    estado = ListaDeTexto(required=False, allow_blank=True)
    materiales = ListaDeTexto(required=False, allow_blank=True)

    def validate_estado(self, v):
        validos = set(consolidado.ESTADOS_SOLICITUD) | set(consolidado.ESTADOS_REMISION)
        malos = [e for e in v if e not in validos]
        if malos:
            raise serializers.ValidationError(f"Estado desconocido: {', '.join(malos)}.")
        return v

    def validate_materiales(self, v):
        try:
            return [int(x) for x in v]
        except ValueError:
            raise serializers.ValidationError(
                "Los materiales van por su número interno, separados por comas."
            ) from None

    def validate(self, d):
        if d.get("desde") and d.get("hasta") and d["desde"] > d["hasta"]:
            raise serializers.ValidationError({"hasta": ["La fecha final es anterior a la inicial."]})
        return d


class ConsolidadoView(APIView):
    """GET: el Excel consolidado (§11.2). Se arma al pedirlo (D25); el permiso está en el servicio."""

    def get(self, request):
        f = FiltrosConsolidado(data=request.query_params)
        f.is_valid(raise_exception=True)
        contenido, acotado = consolidado.consolidado(request.user, f.validated_data, request)
        resp = HttpResponse(contenido, content_type=XLSX)
        resp["Content-Disposition"] = f'attachment; filename="SCM_consolidado_{timezone.localdate():%Y-%m-%d}.xlsx"'
        if acotado:
            resp["X-Excel-Acotado"] = "1"  # la pantalla lo dice; el detalle está en la hoja Filtros (AUD-57)
        return resp


class PersonasView(APIView):
    """GET: quiénes han pedido y quiénes han recibido, para los filtros del reporte."""

    def get(self, request):
        return Response(consolidado.personas(request.user))
