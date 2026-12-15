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


def publicar(tipo, objeto_id, *, usuarios=(), perfiles=(), todos=False):
    """Avisa en vivo a usuarios (ids), perfiles (nombres de grupo) o a todos, después del commit."""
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
    """Cierra los WebSocket abiertos de un usuario (lo usará el panel de usuarios al desactivarlo, #20)."""
    async_to_sync(get_channel_layer().group_send)(grupo_usuario(user_id), {"type": "cerrar"})
