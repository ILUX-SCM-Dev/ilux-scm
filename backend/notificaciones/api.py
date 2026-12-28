import uuid

from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from . import servicios
from .serializers import NotificacionSerializer

MAXIMO = 50
# Avisos de remisiones que apuntan a la solicitud (la campana lleva a su detalle)
DE_SOLICITUD = {
    "remision.generada",
    "remision.despachada",
    "remision.modificada",
    "remision.anulada",
    "remision.pendiente_entrega",
    "remision.recibida",  # #55
    "remision.recibida_novedades",
}


def _numeros(notifs):
    """Número de las solicitudes y remisiones mencionadas, con una consulta por tipo (sin N+1)."""
    from configuracion.consecutivos import formato_remision
    from configuracion.models import Empresa
    from remisiones.models import Remision
    from solicitudes.models import Solicitud

    # remision.generada apunta a la solicitud (la campana lleva al detalle de la solicitud, #41)
    ids = {n.objeto_id for n in notifs if n.tipo.startswith("solicitud.") or n.tipo in DE_SOLICITUD}
    validos = []
    for i in ids:
        try:
            validos.append(str(uuid.UUID(i)))
        except ValueError:
            pass
    numeros = {
        str(pk): num or "Provisional"
        for pk, num in Solicitud.objects.filter(pk__in=validos).values_list("pk", "numero")
    }
    de_remision = [n.objeto_id for n in notifs if n.tipo == "remision.sin_despachar"]
    if de_remision:
        empresa = Empresa.actual()
        for pk, num in Remision.objects.filter(pk__in=de_remision).values_list("pk", "numero"):
            numeros[str(pk)] = f"Remisión {formato_remision(num, empresa)}"
    return numeros


class NotificacionesView(APIView):
    """Mis notificaciones (las últimas 50) y cuántas no he leído. ?no_leidas=1 trae solo las pendientes."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        estado = "no_leidas" if request.query_params.get("no_leidas") == "1" else ""
        lista = list(servicios.mias(request.user, estado)[:MAXIMO])
        datos = NotificacionSerializer(lista, many=True, context={"numeros": _numeros(lista)}).data
        return Response({"no_leidas": servicios.sin_leer(request.user), "results": datos})


class FiltroBandeja(serializers.Serializer):
    estado = serializers.ChoiceField(choices=servicios.ESTADOS, required=False, allow_blank=True)


class BandejaView(APIView):
    """Centro de avisos (#55): todas mis notificaciones, de a 50, con `?estado=no_leidas|leidas`. Trae también cuántas
    faltan por leer, para el contador."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        f = FiltroBandeja(data=request.query_params)
        f.is_valid(raise_exception=True)
        paginador = PageNumberPagination()
        pagina = paginador.paginate_queryset(
            servicios.mias(request.user, f.validated_data.get("estado", "")), request, view=self
        )
        datos = NotificacionSerializer(pagina, many=True, context={"numeros": _numeros(pagina)}).data
        resp = paginador.get_paginated_response(datos)
        resp.data["no_leidas"] = servicios.sin_leer(request.user)
        return resp


class LeerSerializer(serializers.Serializer):
    ids = serializers.ListField(child=serializers.IntegerField(), required=False, max_length=500)
    todas = serializers.BooleanField(required=False, default=False)


class LeerView(APIView):
    """Marca como leídas las indicadas (o todas). Solo las propias: las ajenas se ignoran."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        s = LeerSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        qs = servicios.mias(request.user, "no_leidas")
        if not s.validated_data["todas"]:
            qs = qs.filter(pk__in=s.validated_data.get("ids", []))
        n = qs.update(leida_en=timezone.now())
        return Response({"marcadas": n}, status=status.HTTP_200_OK)
