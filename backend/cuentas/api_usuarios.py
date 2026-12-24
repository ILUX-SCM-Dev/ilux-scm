"""Panel de usuarios (#20). Las reglas están en gestion.py; aquí solo entrada y salida."""

from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from . import gestion
from .models import ficha_de
from .permisos import PERFILES, Puede, perfil_de

User = get_user_model()


def datos(u):
    perfil = perfil_de(u) if u.is_active else _perfil_aunque_inactivo(u)
    return {
        "id": u.id,
        "username": u.username,
        "first_name": u.first_name,
        "last_name": u.last_name,
        "perfil": perfil,
        "perfil_nombre": PERFILES.get(perfil, "Sin perfil"),
        "activo": u.is_active,
        "ultimo_ingreso": u.last_login,
        # Solo para quienes gestionan usuarios (esta API exige usuarios.gestionar)
        "cedula": _cedula(u),
        "eliminable": gestion.eliminable(u),
    }


def _cedula(u):
    try:
        return u.ficha.cedula
    except Exception:  # sin ficha todavía
        return ficha_de(u).cedula


def _perfil_aunque_inactivo(u):
    nombres = {g.name for g in u.groups.all()}
    return next((p for p in PERFILES if p in nombres), None)


class DatosUsuario(serializers.Serializer):
    """Solo que sean textos (AUD-69). Qué es obligatorio y qué vale lo dice gestion.py."""

    username = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    first_name = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    last_name = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    perfil = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    cedula = serializers.CharField(required=False, allow_blank=True, allow_null=True)

    @classmethod
    def de(cls, request):
        s = cls(data=request.data)
        s.is_valid(raise_exception=True)
        return s.validated_data


class UsuariosView(APIView):
    permission_classes = [Puede("usuarios.gestionar")]

    def get(self, request):
        qs = (
            User.objects.filter(is_superuser=False)
            .select_related("ficha")
            .prefetch_related("groups")
            .order_by("-is_active", "first_name")
        )
        return Response([datos(u) for u in qs])

    def post(self, request):
        d = DatosUsuario.de(request)
        u, clave = gestion.crear(
            request.user,
            username=d.get("username"),
            first_name=d.get("first_name"),
            last_name=d.get("last_name", ""),
            perfil=d.get("perfil"),
            cedula=d.get("cedula", ""),
            request=request,
        )
        return Response({**datos(u), "clave_temporal": clave}, status=status.HTTP_201_CREATED)


class UsuarioView(APIView):
    permission_classes = [Puede("usuarios.gestionar")]

    def patch(self, request, pk):
        u = get_object_or_404(User, pk=pk, is_superuser=False)
        d = DatosUsuario.de(request)
        gestion.editar(
            request.user,
            u,
            first_name=d.get("first_name"),
            last_name=d.get("last_name"),
            perfil=d.get("perfil"),
            cedula=d.get("cedula"),
            request=request,
        )
        return Response(datos(u))

    def delete(self, request, pk):
        u = get_object_or_404(User, pk=pk, is_superuser=False)
        gestion.eliminar(request.user, u, request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class EstadoView(APIView):
    permission_classes = [Puede("usuarios.gestionar")]
    activo = True

    def post(self, request, pk):
        u = get_object_or_404(User, pk=pk, is_superuser=False)
        gestion.cambiar_estado(request.user, u, self.activo, request)
        return Response(datos(u))


class RestablecerView(APIView):
    permission_classes = [Puede("usuarios.gestionar")]

    def post(self, request, pk):
        u = get_object_or_404(User, pk=pk, is_superuser=False)
        return Response({"clave_temporal": gestion.restablecer_clave(request.user, u, request)})
