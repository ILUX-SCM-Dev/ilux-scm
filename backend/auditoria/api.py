"""Bitácora con filtros (#166, §12, D19): `/api/bitacora/` y sus opciones. Solo lectura; el permiso y los filtros
se aplican en `auditoria.consulta` (capa de servicios)."""

from rest_framework import serializers
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from cuentas.permisos import Puede
from reportes.api import ListaDeTexto

from . import consulta
from .models import Registro


class FiltrosBitacora(serializers.Serializer):
    usuario = serializers.IntegerField(required=False, min_value=1)
    accion = ListaDeTexto(required=False, allow_blank=True)
    modelo = serializers.CharField(required=False, allow_blank=True, max_length=100)
    objeto = serializers.CharField(required=False, allow_blank=True, max_length=64)
    q = serializers.CharField(required=False, allow_blank=True, max_length=100)
    desde = serializers.DateField(required=False)
    hasta = serializers.DateField(required=False)

    def validate_accion(self, v):
        malas = [a for a in v if a not in Registro.Accion.values]
        if malas:
            raise serializers.ValidationError(f"Acción desconocida: {', '.join(malas)}.")
        return v

    def validate_modelo(self, v):
        if v and not consulta.es_modelo(v):
            raise serializers.ValidationError("Tipo de registro desconocido.")
        return v

    def validate(self, d):
        if d.get("desde") and d.get("hasta") and d["desde"] > d["hasta"]:
            raise serializers.ValidationError({"hasta": ["La fecha final es anterior a la inicial."]})
        return d


class BitacoraView(APIView):
    """GET: los registros, de a 50 y del más nuevo al más viejo (`count`, `next`, `previous`, `results`)."""

    permission_classes = [Puede("bitacora.ver")]

    def get(self, request):
        f = FiltrosBitacora(data=request.query_params)
        f.is_valid(raise_exception=True)
        paginador = PageNumberPagination()
        pagina = paginador.paginate_queryset(consulta.bitacora(request.user, f.validated_data), request, view=self)
        return paginador.get_paginated_response([consulta.fila(r, completa=True) for r in pagina])


class OpcionesView(APIView):
    """GET: acciones, tipos y personas para armar los filtros."""

    permission_classes = [Puede("bitacora.ver")]

    def get(self, request):
        return Response(consulta.opciones(request.user))
