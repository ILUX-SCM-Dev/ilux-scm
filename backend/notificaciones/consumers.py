"""Conexión en vivo /ws/avisos/ (D22).

Solo acepta a quien tiene sesión (la misma cookie de la API) y, por AllowedHostsOriginValidator, solo desde el
dominio propio. Cada conexión entra a los grupos de su usuario, sus perfiles y el grupo de todos.
"""

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from .eventos import GRUPO_TODOS, grupo_perfil, grupo_sesion, grupo_usuario

SIN_SESION = 4401
CERRADA_POR_EL_SERVIDOR = 4403


class AvisosConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        user = self.scope.get("user")
        if user is None or not user.is_authenticated:
            await self.close(code=SIN_SESION)
            return
        perfiles = await database_sync_to_async(lambda: list(user.groups.values_list("name", flat=True)))()
        self.grupos = [GRUPO_TODOS, grupo_usuario(user.pk)] + [grupo_perfil(p) for p in perfiles]
        sesion = getattr(self.scope.get("session"), "session_key", None)
        if sesion:
            self.grupos.append(grupo_sesion(sesion))  # para cerrarla al salir de este dispositivo
        for g in self.grupos:
            await self.channel_layer.group_add(g, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        for g in getattr(self, "grupos", []):
            await self.channel_layer.group_discard(g, self.channel_name)

    async def receive_json(self, content, **kwargs):
        # El canal es solo de bajada: lo que mande el navegador se ignora (para cambiar datos está la API)
        if content.get("tipo") == "ping":
            await self.send_json({"tipo": "pong"})

    async def aviso(self, evento):
        await self.send_json({"tipo": evento["tipo"], "id": evento["id"]})

    async def cerrar(self, evento):
        await self.close(code=CERRADA_POR_EL_SERVIDOR)
