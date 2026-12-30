"""`/api/tablero/` (D32): la foto de cómo van las solicitudes y las remisiones, para la directora. Solo lectura."""

from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from configuracion.consecutivos import formato_remision
from configuracion.models import Empresa
from cuentas.permisos import Puede

from .tablero import tablero

MAX_DIAS = 366


class FiltrosTablero(serializers.Serializer):
    periodo = serializers.ChoiceField(choices=["semana", "mes", "fechas"], default="mes")
    desde = serializers.DateField(required=False)
    hasta = serializers.DateField(required=False)
    proyecto = serializers.IntegerField(required=False, min_value=1)
    cliente = serializers.IntegerField(required=False, min_value=1)

    def validate(self, d):
        if d["periodo"] == "fechas":
            faltan = {k: ["Elige la fecha."] for k in ("desde", "hasta") if not d.get(k)}
            if faltan:
                raise serializers.ValidationError(faltan)
            if d["desde"] > d["hasta"]:
                raise serializers.ValidationError({"hasta": ["La fecha final es anterior a la inicial."]})
            if (d["hasta"] - d["desde"]).days > MAX_DIAS:
                raise serializers.ValidationError({"hasta": ["Elige un periodo de un año o menos."]})
        return d


class TableroView(APIView):
    permission_classes = [Puede("tablero.ver")]

    def get(self, request):
        f = FiltrosTablero(data=request.query_params)
        f.is_valid(raise_exception=True)
        datos = tablero(request.user, f.validated_data)
        empresa = Empresa.actual()  # una vez: el formato del número de remisión
        for x in datos["novedades"] + [a for a in datos["atascos"]["filas"] if a["tipo"] == "remision"]:
            x["numero"] = formato_remision(x["numero"], empresa)
        return Response(datos)
