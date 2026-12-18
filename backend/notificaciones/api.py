import uuid

from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Notificacion
from .serializers import NotificacionSerializer

MAXIMO = 50
# Avisos de remisiones que apuntan a la solicitud (la campana lleva a su detalle)
DE_SOLICITUD = {
    "remision.generada",
    "remision.despachada",
    "remision.modificada",
    "remision.anulada",
    "remision.pendiente_entrega",
}


def _numeros(notifs):
    """Número SOL de las solicitudes mencionadas, en una sola consulta (sin N+1)."""
    from solicitudes.models import Solicitud

    # remision.generada apunta a la solicitud (la campana lleva al detalle de la solicitud, #41)
    ids = {n.objeto_id for n in notifs if n.tipo.startswith("solicitud.") or n.tipo in DE_SOLICITUD}
    validos = []
    for i in ids:
        try:
            validos.append(str(uuid.UUID(i)))
        except ValueError:
            pass
    return {
        str(pk): num or "Provisional"
        for pk, num in Solicitud.objects.filter(pk__in=validos).values_list("pk", "numero")
    }


class NotificacionesView(APIView):
    """Mis notificaciones (las últimas 50) y cuántas no he leído. ?no_leidas=1 trae solo las pendientes."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = Notificacion.objects.filter(destinatario=request.user)
        no_leidas = qs.filter(leida_en__isnull=True).count()
        if request.query_params.get("no_leidas") == "1":
            qs = qs.filter(leida_en__isnull=True)
        lista = list(qs[:MAXIMO])
        datos = NotificacionSerializer(lista, many=True, context={"numeros": _numeros(lista)}).data
        return Response({"no_leidas": no_leidas, "results": datos})


class LeerSerializer(serializers.Serializer):
    ids = serializers.ListField(child=serializers.IntegerField(), required=False, max_length=500)
    todas = serializers.BooleanField(required=False, default=False)


class LeerView(APIView):
    """Marca como leídas las indicadas (o todas). Solo las propias: las ajenas se ignoran."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        s = LeerSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        qs = Notificacion.objects.filter(destinatario=request.user, leida_en__isnull=True)
        if not s.validated_data["todas"]:
            qs = qs.filter(pk__in=s.validated_data.get("ids", []))
        n = qs.update(leida_en=timezone.now())
        return Response({"marcadas": n}, status=status.HTTP_200_OK)
