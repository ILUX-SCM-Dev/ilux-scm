"""Decorador para las acciones que puede reenviar la cola del celular (#25).

    @action(detail=False, methods=["post"])
    @transaction.atomic
    @idempotente
    def guardar(self, request): ...

Va DENTRO de la transacción de la vista: la acción y su respuesta guardada se confirman juntas. Si dos copias de la
misma acción llegan a la vez, la segunda choca con la clave, se deshace entera y responde 409 (el celular reintenta y
recibe la respuesta guardada).

Sin la cabecera Idempotency-Key la vista funciona igual que siempre (por ejemplo, desde otra pantalla con señal).

La clave solo repite la MISMA operación (AUD-06): se guarda una huella SHA-256 de método, ruta y contenido. Si llega
la misma clave con otra operación, se responde 422 `clave_reutilizada` y no se ejecuta nada: nunca se devuelve la
respuesta de otra operación como si esta hubiera funcionado.
"""

import functools
import hashlib
import json
import uuid

from django.db import IntegrityError, transaction
from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.response import Response
from rest_framework.utils.encoders import JSONEncoder

from .models import AccionSincronizada

CABECERA = "HTTP_IDEMPOTENCY_KEY"


class EnProceso(APIException):
    """Conflicto TEMPORAL: otra copia de la misma acción está guardándose. La cola la reintenta (AUD-01)."""

    status_code = status.HTTP_409_CONFLICT
    default_detail = "Esta acción ya se está procesando. Se reintentará."
    default_code = "en_proceso"


def _normal(v):
    """Contenido de la petición en una forma estable (sin depender del orden de las llaves)."""
    if hasattr(v, "lists"):  # QueryDict de un formulario
        return {k: [_normal(x) for x in vs] for k, vs in v.lists()}
    if isinstance(v, dict):
        return {str(k): _normal(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_normal(x) for x in v]
    if hasattr(v, "read") and hasattr(v, "size"):  # archivo subido: nombre y tamaño, no su contenido
        return f"archivo:{getattr(v, 'name', '')}:{v.size}"
    return v


def huella_de(request):
    """SHA-256 de método, ruta y contenido. No guarda el contenido (puede traer firmas)."""
    try:
        cuerpo = _normal(request.data)
    except Exception:  # noqa: BLE001  cuerpo ilegible: lo rechazará la vista
        cuerpo = None
    texto = json.dumps(cuerpo, sort_keys=True, default=str, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(f"{request.method}\n{request.path}\n{texto}".encode()).hexdigest()


def _para_guardar(data):
    """La respuesta tal como la ve el cliente (fechas, decimales y UUID como texto). Sin esto, una respuesta con
    una fecha cruda hacía fallar el guardado y la acción se deshacía con un 500 en cada reintento."""
    return json.loads(json.dumps(data, cls=JSONEncoder))


def _misma_operacion(previa, request, huella):
    if previa.huella:
        return previa.huella == huella
    # Registro anterior a la huella (#25): al menos método y ruta deben coincidir
    return previa.metodo == request.method and previa.ruta == request.path[:200]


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
        huella = huella_de(request)
        previa = AccionSincronizada.objects.filter(clave=clave).first()
        if previa is not None:
            if previa.usuario_id != request.user.pk:
                # Una clave de otra persona no se revela ni se reutiliza
                return Response(
                    {"detail": "Idempotency-Key ya usada.", "codigo": "clave_ajena"}, status=status.HTTP_409_CONFLICT
                )
            if not _misma_operacion(previa, request, huella):
                return Response(
                    {
                        "detail": "Esta Idempotency-Key ya se usó para otra operación. No se hizo nada.",
                        "codigo": "clave_reutilizada",
                    },
                    status=status.HTTP_422_UNPROCESSABLE_ENTITY,
                )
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
                        huella=huella,
                        estado_http=respuesta.status_code,
                        respuesta=_para_guardar(getattr(respuesta, "data", None)),
                    )
            except IntegrityError:
                # Otra copia de la misma acción llegó al mismo tiempo y ganó: esta se deshace entera
                raise EnProceso() from None
        return respuesta

    return envoltura
