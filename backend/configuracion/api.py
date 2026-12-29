"""API de la configuración de la empresa y las unidades (#63). Las reglas están en servicios.py."""

from django.http import HttpResponse
from django.utils.http import quote_etag
from rest_framework import serializers, status
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from config.red import LimitePublico
from cuentas.permisos import Puede, PuedeEscribir

from . import consecutivos, servicios
from .models import Empresa, Unidad


class Mayusculas(serializers.CharField):
    """Pasa a mayúsculas antes de validar (prefijos y códigos). Las reglas finales las revisa el modelo."""

    def to_internal_value(self, data):
        return super().to_internal_value(data).strip().upper()


class EmpresaSerializer(serializers.ModelSerializer):
    prefijo_solicitud = Mayusculas(max_length=10, required=False)
    tiene_logo = serializers.BooleanField(read_only=True)

    class Meta:
        model = Empresa
        fields = [*servicios.CAMPOS_EMPRESA, "tiene_logo", "version", "actualizada_en"]
        read_only_fields = ["version", "actualizada_en"]


class UnidadSerializer(serializers.ModelSerializer):
    codigo = Mayusculas(max_length=10)

    class Meta:
        model = Unidad
        fields = ["id", "codigo", "nombre", "admite_decimales", "activa"]


def datos_publicos(e):
    """Lo que ve cualquiera, incluso sin sesión (pantalla de inicio de sesión y verificación del QR)."""
    return {
        "nombre": e.nombre,
        "color_principal": e.color_principal,
        "tiene_logo": e.tiene_logo,
        "logo": e.huella_logo,
        "falta_identidad": e.falta_identidad,
        "version": e.version,
    }


class PublicaView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [LimitePublico]

    def get(self, request):
        return Response(datos_publicos(Empresa.actual()))


class ConfiguracionView(APIView):
    """GET: cualquier usuario con sesión (las pantallas usan las opciones del flujo). PATCH: administrador."""

    permission_classes = [PuedeEscribir("configuracion.gestionar")]

    def get(self, request):
        return Response(EmpresaSerializer(Empresa.actual()).data)

    def patch(self, request):
        s = EmpresaSerializer(Empresa.actual(), data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        version = serializers.IntegerField(allow_null=True).run_validation(request.data.get("version"))
        e = servicios.actualizar_empresa(request.user, s.validated_data, version, request)
        return Response(EmpresaSerializer(e).data)


class LogoView(APIView):
    """GET sin sesión (el logo sale en la pantalla de inicio de sesión). PUT y DELETE: administrador."""

    parser_classes = [MultiPartParser]

    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else [Puede("configuracion.gestionar")()]

    def get_authenticators(self):
        return [] if self.request.method == "GET" else super().get_authenticators()

    def get_throttles(self):
        return [LimitePublico()] if self.request.method == "GET" else super().get_throttles()

    def get(self, request):
        e = Empresa.actual()
        if not e.logo:
            return HttpResponse(status=status.HTTP_404_NOT_FOUND)
        etag = quote_etag(f"logo-{e.huella_logo}")
        if request.headers.get("If-None-Match") == etag:
            return HttpResponse(status=status.HTTP_304_NOT_MODIFIED)
        resp = HttpResponse(bytes(e.logo), content_type=e.logo_tipo)
        resp["ETag"] = etag
        resp["Cache-Control"] = "public, max-age=300"
        resp["X-Content-Type-Options"] = "nosniff"
        return resp

    def put(self, request):
        archivo = request.FILES.get("logo")
        if archivo is None:
            return Response({"detail": "Adjunta el archivo del logo en el campo 'logo'."}, status=400)
        e = servicios.poner_logo(request.user, archivo, request)
        return Response(datos_publicos(e))

    def delete(self, request):
        return Response(datos_publicos(servicios.quitar_logo(request.user, request)))


class UnidadesView(APIView):
    permission_classes = [PuedeEscribir("configuracion.gestionar")]

    def get(self, request):
        qs = Unidad.objects.all()
        if request.query_params.get("todas") != "1":
            qs = qs.filter(activa=True)
        return Response(UnidadSerializer(qs, many=True).data)

    def post(self, request):
        s = UnidadSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        u = servicios.guardar_unidad(request.user, s.validated_data, request=request)
        return Response(UnidadSerializer(u).data, status=status.HTTP_201_CREATED)


class UnidadView(APIView):
    permission_classes = [Puede("configuracion.gestionar")]

    def patch(self, request, pk):
        u = Unidad.objects.filter(pk=pk).first()
        if u is None:
            return Response({"detail": "La unidad no existe."}, status=404)
        s = UnidadSerializer(u, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        u = servicios.guardar_unidad(request.user, s.validated_data, unidad=u, request=request)
        return Response(UnidadSerializer(u).data)


class ConsecutivosView(APIView):
    """GET: próximos números (administrador). POST {tipo, siguiente}: fija el próximo, solo hacia adelante (D7, D9)."""

    permission_classes = [Puede("consecutivos.fijar")]

    def get(self, request):
        return Response(consecutivos.estado())

    def post(self, request):
        datos = consecutivos.fijar_siguiente(
            request.user, request.data.get("tipo"), request.data.get("siguiente"), request
        )
        return Response(datos)
