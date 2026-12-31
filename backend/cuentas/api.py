"""Inicio y cierre de sesión con cookie (D26, issue #62).

Flujo de la PWA: GET csrf/ (deja la cookie csrftoken) -> POST login/ con la cabecera X-CSRFToken -> la sesión
queda en una cookie HttpOnly que el JavaScript no puede leer. La sesión dura las horas que fija la configuración de
la empresa desde que se inicia (no se alarga con el uso ni se cierra por inactividad).
"""

from datetime import timedelta

from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.http import JsonResponse
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.csrf import csrf_failure
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import serializers, status
from rest_framework.exceptions import Throttled, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from auditoria.models import Registro
from auditoria.servicios import registrar
from config.red import LimitePorVista, LimitePublico
from configuracion.models import Empresa
from notificaciones.eventos import cerrar_sesion

from . import gestion
from .seguridad import ControlIntentos
from .usuarios import cuenta_de, datos_usuario


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfView(APIView):
    """Deja la cookie csrftoken. La PWA la pide al abrir y antes de iniciar sesión."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [LimitePublico]

    def get(self, request):
        return Response(status=status.HTTP_204_NO_CONTENT)


class Credenciales(serializers.Serializer):
    """Solo que sean textos (AUD-69): con un número o una lista respondía 500. Vacías son una clave incorrecta."""

    username = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    password = serializers.CharField(required=False, allow_blank=True, allow_null=True, trim_whitespace=False)


class CambioDeClave(serializers.Serializer):
    actual = serializers.CharField(required=False, allow_blank=True, allow_null=True, trim_whitespace=False)
    nueva = serializers.CharField(required=False, allow_blank=True, allow_null=True, trim_whitespace=False)


def _leer(Forma, request):
    f = Forma(data=request.data)
    f.is_valid(raise_exception=True)
    return f.validated_data


def _bloqueado(espera):
    """Dice cuánto esperar y qué más se puede hacer (AUD-131). Con `wait` en el constructor, DRF le pega una segunda
    frase en segundos; puesto después solo sale en la cabecera Retry-After."""
    minutos = -(-espera // 60)
    e = Throttled(
        detail=f"Demasiados intentos. Espera {minutos} {'minuto' if minutos == 1 else 'minutos'} o pídele a la líder "
        "de servicios una clave nueva."
    )
    e.wait = espera
    return e


@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    # Límite por IP: la oficina comparte una IP, por eso es holgado; el bloqueo por usuario frena a quien adivina claves
    throttle_classes = [LimitePorVista]
    throttle_scope = "login"

    def throttled(self, request, wait):
        raise Throttled(wait=wait, detail="Demasiados inicios de sesión desde esta red. Espera un momento.")

    def post(self, request):
        datos = _leer(Credenciales, request)
        usuario = (datos.get("username") or "").strip()
        espera, ultimo_intento = ControlIntentos.apartar(usuario)
        if espera:
            raise _bloqueado(espera)
        user = authenticate(request, username=cuenta_de(usuario), password=datos.get("password") or "")
        if user is None:  # clave mala, usuario inexistente o desactivado: el mismo mensaje
            # La bitácora guarda lo que se escribió: sirve para ver ataques a un usuario aunque no exista
            registrar(Registro.Accion.INICIO_FALLIDO, usuario_texto=usuario, request=request)
            if ultimo_intento:
                registrar(Registro.Accion.BLOQUEO, usuario_texto=usuario, request=request)
            raise ValidationError("Usuario o contraseña incorrectos.")
        ControlIntentos.limpiar(usuario)
        login(request, user)  # crea la sesión nueva y cambia el token CSRF
        # Vence a las horas configuradas de iniciada, se use o no (con una fecha fija no se alarga con cada petición)
        horas = Empresa.actual().sesion_horas  # la fija el administrador (#63)
        request.session.set_expiry(timezone.now() + timedelta(hours=horas))
        registrar(Registro.Accion.INICIAR_SESION, usuario=user, request=request)
        return Response({"user": datos_sesion(request)})


class LogoutView(APIView):
    # Sin sesión (ya vencida) también responde 204: cerrar sesión nunca debe fallar en el celular
    permission_classes = [AllowAny]

    def post(self, request):
        if request.user.is_authenticated:
            registrar(Registro.Accion.CERRAR_SESION, usuario=request.user, request=request)
        clave = request.session.session_key
        logout(request)
        cerrar_sesion(clave)  # el WebSocket de este dispositivo se cierra con la sesión (#66)
        return Response(status=status.HTTP_204_NO_CONTENT)


def datos_sesion(request):
    """El usuario y hasta cuándo vale su sesión: sin señal, el celular deja de trabajar a esa hora (#25, D11)."""
    return {**datos_usuario(request.user), "sesion_vence": request.session.get_expiry_date().isoformat()}


class YoView(APIView):
    def get(self, request):
        return Response(datos_sesion(request))


class CambiarClaveView(APIView):
    """La persona cambia su propia contraseña (obligatorio si tiene una temporal, #20)."""

    def post(self, request):
        datos = _leer(CambioDeClave, request)
        gestion.cambiar_mi_clave(request.user, datos.get("actual"), datos.get("nueva"), request)
        update_session_auth_hash(request, request.user)  # la sesión sigue abierta con la clave nueva
        return Response({"user": datos_sesion(request)})


def csrf_fallido(request, reason=""):
    """En la API responde JSON (la PWA renueva la cookie y reintenta); en el /admin, la página normal de Django."""
    if request.path.startswith("/api/"):
        return JsonResponse(
            {"detail": "CSRF: la protección de la sesión venció. Recarga la página e inténtalo de nuevo."},
            status=403,
        )
    return csrf_failure(request, reason=reason)
