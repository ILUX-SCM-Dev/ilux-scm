"""Conexión en vivo /ws/avisos/ (D22).

Solo acepta a quien tiene sesión (la misma cookie de la API) y, por AllowedHostsOriginValidator, solo desde el
dominio propio. Cada conexión entra a los grupos de su usuario, sus perfiles y el grupo de todos.
"""

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from cuentas.permisos import perfil_de

from .eventos import GRUPO_TODOS, grupo_perfil, grupo_sesion, grupo_usuario

SIN_SESION = 4401
CERRADA_POR_EL_SERVIDOR = 4403


def perfiles_de_avisos(user):
    """Los de sus grupos y el de `perfil_de`: un superusuario sin grupo cuenta como Administrador, igual que en los
    permisos. Antes no recibía ningún aviso en vivo aunque la cabecera decía «en vivo» (AUD-139)."""
    return sorted({*user.groups.values_list("name", flat=True), perfil_de(user)} - {None})


class AvisosConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        user = self.scope.get("user")
        if user is None or not user.is_authenticated:
            await self.close(code=SIN_SESION)
            return
        perfiles = await database_sync_to_async(perfiles_de_avisos)(user)
        self.grupos = [GRUPO_TODOS, grupo_usuario(user.pk)] + [grupo_perfil(p) for p in perfiles]
        sesion = getattr(self.scope.get("session"), "session_key", None)
        self.sesion = sesion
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
            # AUD-14: en cada ping (cada 25 s) se revisa que la sesión siga viva. Si venció sola, la cerraron en
            # otro lado o se borró al desactivar al usuario o cambiarle el perfil (aunque Valkey no haya podido
            # avisar el cierre), se cierra con 4401 y el navegador vuelve al inicio de sesión.
            if not await self._sesion_vigente():
                await self.close(code=SIN_SESION)
                return
            await self.send_json({"tipo": "pong"})

    @database_sync_to_async
    def _sesion_vigente(self):
        from django.contrib.sessions.models import Session
        from django.utils import timezone

        if not self.sesion:
            return True  # conexión sin cookie de sesión (pruebas): la autenticación ya se revisó al conectar
        return Session.objects.filter(session_key=self.sesion, expire_date__gt=timezone.now()).exists()

    async def aviso(self, evento):
        await self.send_json({"tipo": evento["tipo"], "id": evento["id"]})

    async def cerrar(self, evento):
        await self.close(code=CERRADA_POR_EL_SERVIDOR)
