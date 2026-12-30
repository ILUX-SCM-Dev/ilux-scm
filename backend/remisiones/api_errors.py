"""Convierte los errores de reglas de negocio (ValidationError de Django) en respuestas 400 claras."""

from math import ceil

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from django.http import Http404
from rest_framework import status
from rest_framework.exceptions import APIException, NotFound, Throttled, ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler


def _texto(errores):
    if isinstance(errores, dict):
        return " ".join(_texto(v) for v in errores.values())
    if isinstance(errores, (list, tuple)):
        return " ".join(_texto(v) for v in errores)
    return str(errores)


def manejador(exc, context):
    if isinstance(exc, DjangoValidationError):
        cuerpo = {"detail": " ".join(exc.messages)}
        if hasattr(exc, "error_dict"):  # de qué campo es cada error, para mostrarlo al lado (AUD-117)
            cuerpo["errores"] = exc.message_dict
        return Response(cuerpo, status=status.HTTP_400_BAD_REQUEST)
    if isinstance(exc, IntegrityError):
        return Response(
            {"detail": "No se pudo guardar por una restricción de datos (¿duplicado?)."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if isinstance(exc, Http404):  # el texto de Django viene en inglés (AUD-77)
        exc = NotFound("No lo encontramos, o tu perfil no puede verlo.")
    resp = exception_handler(exc, context)
    if isinstance(exc, Throttled) and exc.wait and str(exc.detail).startswith(str(Throttled.default_detail)):
        # El de DRF dice «Solicitud fue regulada (throttled)» y parece hablar del pedido (AUD-143). El ingreso trae el suyo
        n = ceil(exc.wait)
        espera = "1 segundo" if n == 1 else f"{n} segundos"
        resp.data["detail"] = f"Hay muchas acciones seguidas. Espera {espera} y vuelve a intentarlo."
    if resp is not None and "detail" not in (resp.data if isinstance(resp.data, dict) else {}):
        # Unifica: siempre {"detail": "texto legible", "errores": {...}}
        resp.data = {"detail": _texto(resp.data), "errores": resp.data}
    if resp is not None and isinstance(resp.data, dict) and "codigo" not in resp.data:
        # Código estable para que el cliente decida sin leer el texto (AUD-01): en_proceso, version, estado...
        if isinstance(exc, ValidationError):
            resp.data["codigo"] = "validacion"
        elif isinstance(exc, APIException) and isinstance(exc.get_codes(), str):
            resp.data["codigo"] = exc.get_codes()
    return resp
