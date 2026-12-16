"""Decorador para las acciones que puede reenviar la cola del celular (#25).

    @action(detail=False, methods=["post"])
    @transaction.atomic
    @idempotente
    def guardar(self, request): ...

Va DENTRO de la transacción de la vista: la acción y su respuesta guardada se confirman juntas. Si dos copias de la
misma acción llegan a la vez, la segunda choca con la clave, se deshace entera y responde 409 (el celular reintenta y
recibe la respuesta guardada).

Sin la cabecera Idempotency-Key la vista funciona igual que siempre (por ejemplo, desde otra pantalla con señal).
"""

import functools
import uuid

from django.db import IntegrityError, transaction
from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.response import Response

from .models import AccionSincronizada

CABECERA = "HTTP_IDEMPOTENCY_KEY"


class EnProceso(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Esta acción ya se está procesando. Se reintentará."
    default_code = "en_proceso"


def _clave(request):
    valor = request.META.get(CABECERA)
    if not valor:
        return None
    try:
        return uuid.UUID(valor)
    except ValueError:
        return False


def idempotente(vista):
    @functools.wraps(vista)
    def envoltura(self, request, *args, **kwargs):
        clave = _clave(request)
        if clave is None:
            return vista(self, request, *args, **kwargs)
        if clave is False:
            return Response({"detail": "Idempotency-Key debe ser un UUID."}, status=status.HTTP_400_BAD_REQUEST)
        previa = AccionSincronizada.objects.filter(clave=clave).first()
        if previa is not None:
            if previa.usuario_id != request.user.pk:
                # Una clave de otra persona no se revela ni se reutiliza
                return Response({"detail": "Idempotency-Key ya usada."}, status=status.HTTP_409_CONFLICT)
            r = Response(previa.respuesta, status=previa.estado_http)
            r["Idempotent-Replayed"] = "true"
            return r
        try:
            # Punto de guardado propio: si la acción se rechaza, se deshace lo que alcanzó a hacer, pero el rechazo
            # queda guardado para responder igual si el celular la reenvía
            with transaction.atomic():
                respuesta = vista(self, request, *args, **kwargs)
        except Exception as exc:  # noqa: BLE001
            respuesta = self.handle_exception(exc)  # mismo formato de error que el resto de la API (o re-lanza)
            if respuesta.status_code >= 500:
                raise
        # Se guardan las respuestas definitivas (éxito o rechazo de la regla); un 5xx se puede reintentar
        if respuesta.status_code < 500:
            try:
                with transaction.atomic():
                    AccionSincronizada.objects.create(
                        clave=clave,
                        usuario=request.user,
                        metodo=request.method,
                        ruta=request.path[:200],
                        estado_http=respuesta.status_code,
                        respuesta=getattr(respuesta, "data", None),
                    )
            except IntegrityError:
                # Otra copia de la misma acción llegó al mismo tiempo y ganó: esta se deshace entera
                raise EnProceso() from None
        return respuesta

    return envoltura
