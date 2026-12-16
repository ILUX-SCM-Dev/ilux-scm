"""Único punto por donde se publican avisos en vivo (D22).

Por el WebSocket solo viaja {"tipo", "id"}: la pantalla pide el detalle a la API, que vuelve a revisar permisos.
Los avisos se mandan cuando la transacción se confirma; si algo falla y se deshace, no sale ningún aviso.
"""

import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction

# AUD-07 (auditoría 2): los avisos son "mejor esfuerzo". La base de datos es la fuente de verdad (D22): si Valkey o
# la capa de canales fallan DESPUÉS de confirmar, la operación ya quedó hecha y no se reporta como error; el fallo
# va a este log, las notificaciones guardadas sobreviven y el navegador recupera todo al reconectar.
log = logging.getLogger("scm.avisos")


def grupo_usuario(user_id):
    return f"usuario_{user_id}"


def grupo_perfil(perfil):
    return f"perfil_{perfil}"


GRUPO_TODOS = "todos"


def grupo_sesion(session_key):
    return f"sesion_{session_key}"


def es_refresco(tipo):
    """`catalogo.cambio`, `proyectos.cambio`, `solicitud.cambio`: solo piden refrescar pantallas (no se guardan)."""
    return tipo.endswith(".cambio")


def _guardar_notificaciones(tipo, objeto_id, usuarios, perfiles):
    from django.contrib.auth import get_user_model
    from django.db.models import Q

    from .models import Notificacion

    filtro = Q(pk__in=list(usuarios))
    if perfiles:
        filtro |= Q(groups__name__in=list(perfiles))
    ids = get_user_model().objects.filter(filtro, is_active=True).values_list("pk", flat=True).distinct()
    Notificacion.objects.bulk_create(Notificacion(destinatario_id=u, tipo=tipo, objeto_id=str(objeto_id)) for u in ids)


def publicar(tipo, objeto_id, *, usuarios=(), perfiles=(), todos=False):
    """Avisa en vivo a usuarios (ids), perfiles (nombres de grupo) o a todos, después del commit.

    Los avisos dirigidos (no los de refresco) se guardan también como Notificacion dentro de la misma transacción:
    si el cambio se deshace, tampoco queda la notificación (#66)."""
    if not es_refresco(tipo) and (usuarios or perfiles):
        _guardar_notificaciones(tipo, objeto_id, usuarios, perfiles)
    grupos = [grupo_usuario(u) for u in usuarios] + [grupo_perfil(p) for p in perfiles]
    if todos:
        grupos.append(GRUPO_TODOS)
    mensaje = {"type": "aviso", "tipo": tipo, "id": str(objeto_id)}

    def enviar():
        _enviar_a_grupos(grupos, mensaje, f"aviso {tipo} ({objeto_id})")

    # robust=True: si aun así algo fallara dentro de enviar(), Django lo registra y sigue con los demás on_commit
    transaction.on_commit(enviar, robust=True)


def _enviar_a_grupos(grupos, mensaje, que):
    """Manda a cada grupo por separado: uno caído no impide avisar a los demás. Nunca lanza."""
    try:
        capa = get_channel_layer()
    except Exception:  # noqa: BLE001 configuración o Valkey caídos
        log.exception("No se pudo obtener la capa de canales para %s", que)
        return
    if capa is None:
        log.error("Sin capa de canales configurada: no se envió %s", que)
        return
    for g in grupos:
        try:
            async_to_sync(capa.group_send)(g, mensaje)
        except Exception:  # noqa: BLE001 Valkey caído o lento: se registra y se sigue
            log.exception("No se pudo enviar %s al grupo %s", que, g)


def cerrar_conexiones(user_id):
    """Cierra todos los WebSocket abiertos de un usuario (al desactivarlo o cambiarle el perfil, #20).

    Si Valkey no responde, se registra y no se lanza: la sesión HTTP ya se borró y el WebSocket huérfano se cierra
    solo en su siguiente revisión de sesión (consumers.AvisosConsumer, AUD-14)."""
    _enviar_a_grupos([grupo_usuario(user_id)], {"type": "cerrar"}, f"cierre de conexiones del usuario {user_id}")


def cerrar_sesion(session_key):
    """Cierra solo los WebSocket de esa sesión (al cerrar sesión en un dispositivo; los demás siguen, #66)."""
    if session_key:
        _enviar_a_grupos([grupo_sesion(session_key)], {"type": "cerrar"}, "cierre de una sesión")
