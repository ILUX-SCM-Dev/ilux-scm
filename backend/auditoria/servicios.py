"""Única forma de escribir en la bitácora (#21). Todas las features llaman a `registrar`.

Uso típico en la capa de servicios:

    antes = instantanea(solicitud, CAMPOS)
    ...cambia y guarda...
    registrar(Registro.Accion.MODIFICAR, usuario=user, objeto=solicitud,
              cambios=diferencias(antes, instantanea(solicitud, CAMPOS)), request=request)

Se llama dentro de la misma transacción que el cambio: si el cambio se deshace, el registro también.
"""

import datetime
import uuid
from decimal import Decimal

from django.db.models import Model

from .models import Registro

LARGO_DISPOSITIVO = 255


def _valor(v):
    """Lleva un valor a algo que se pueda guardar en JSON y leer después."""
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    if isinstance(v, Decimal):
        return str(v)
    if isinstance(v, (datetime.datetime, datetime.date, datetime.time)):
        return v.isoformat()
    if isinstance(v, uuid.UUID):
        return str(v)
    if isinstance(v, Model):
        return {"id": _valor(v.pk), "texto": str(v)[:120]}
    if isinstance(v, (list, tuple, set)):
        return [_valor(x) for x in v]
    if isinstance(v, dict):
        return {str(k): _valor(x) for k, x in v.items()}
    return str(v)


def instantanea(obj, campos):
    """Valores de `campos` de `obj` (las llaves foráneas como {id, texto})."""
    return {c: _valor(getattr(obj, c)) for c in campos}


def diferencias(antes, despues):
    """{"campo": [antes, despues]} solo con lo que cambió."""
    claves = list(dict.fromkeys([*antes, *despues]))
    return {c: [antes.get(c), despues.get(c)] for c in claves if antes.get(c) != despues.get(c)}


def ip_de(request):
    """IP del cliente. En producción Uvicorn ya pone en REMOTE_ADDR la IP real (--proxy-headers), así que no se
    lee X-Forwarded-For a mano: cualquiera puede escribir esa cabecera."""
    return (request.META.get("REMOTE_ADDR") or None) if request is not None else None


def registrar(
    accion,
    *,
    usuario=None,
    usuario_texto="",
    objeto=None,
    modelo="",
    objeto_id="",
    objeto_texto="",
    cambios=None,
    detalle="",
    request=None,
    fecha_dispositivo=None,
):
    """Agrega un registro a la bitácora y lo devuelve.

    - `objeto`: la instancia afectada; de ella salen modelo, id y texto (se pueden dar a mano si no hay instancia).
    - `request`: de ahí salen la IP, el dispositivo y, si no se da `usuario`, el usuario con sesión.
    - `fecha_dispositivo`: hora real del celular cuando la acción se hizo sin señal (D11).
    """
    if usuario is None and request is not None:
        u = getattr(request, "user", None)
        if u is not None and u.is_authenticated:
            usuario = u
    if usuario is not None and not usuario_texto:
        usuario_texto = usuario.get_username()
    if objeto is not None:
        modelo = modelo or objeto._meta.label
        objeto_id = objeto_id or str(objeto.pk)
        objeto_texto = objeto_texto or str(objeto)
    dispositivo = request.META.get("HTTP_USER_AGENT", "")[:LARGO_DISPOSITIVO] if request is not None else ""
    return Registro.objects.create(
        accion=accion,
        usuario=usuario,
        usuario_texto=(usuario_texto or "")[:150],
        modelo=modelo,
        objeto_id=str(objeto_id)[:64],
        objeto_texto=(objeto_texto or "")[:255],
        cambios=_valor(cambios or {}),
        detalle=detalle or "",
        ip=ip_de(request),
        dispositivo=dispositivo,
        fecha_dispositivo=fecha_dispositivo,
    )


def tiene_historial(obj, ignorar=()):
    """Ajustes 18 dic: ¿algo de la app apunta a `obj` y lo protege? Recorre las relaciones inversas con
    `on_delete` PROTECT, RESTRICT o SET_NULL (solicitudes, remisiones, bitácora como autor, firmas…). Lo que se
    borraría en cascada con él (su ficha, sus notificaciones) no cuenta. Solo se elimina lo que no tiene historial
    (D26: lo demás se desactiva o se archiva)."""
    from django.db import models as m

    for rel in obj._meta.get_fields(include_hidden=True):
        if not (rel.auto_created and not rel.concrete and (rel.one_to_many or rel.one_to_one)):
            continue
        if rel.related_model in ignorar or rel.on_delete not in (m.PROTECT, m.RESTRICT, m.SET_NULL):
            continue
        if rel.related_model._base_manager.filter(**{rel.field.name: obj}).exists():
            return True
    return False
