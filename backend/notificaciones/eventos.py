"""Único punto por donde se publican avisos en vivo (D22).

Por el WebSocket solo viaja {"tipo", "id"}: la pantalla pide el detalle a la API, que vuelve a revisar permisos.
Los avisos se mandan cuando la transacción se confirma; si algo falla y se deshace, no sale ningún aviso.
"""

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction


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
        capa = get_channel_layer()
        for g in grupos:
            async_to_sync(capa.group_send)(g, mensaje)

    transaction.on_commit(enviar)


def cerrar_conexiones(user_id):
    """Cierra todos los WebSocket abiertos de un usuario (al desactivarlo, #20)."""
    async_to_sync(get_channel_layer().group_send)(grupo_usuario(user_id), {"type": "cerrar"})


def cerrar_sesion(session_key):
    """Cierra solo los WebSocket de esa sesión (al cerrar sesión en un dispositivo; los demás siguen, #66)."""
    if session_key:
        async_to_sync(get_channel_layer().group_send)(grupo_sesion(session_key), {"type": "cerrar"})
