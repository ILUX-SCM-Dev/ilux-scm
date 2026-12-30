"""Canal en vivo: sesión, origen, grupos y publicación después del commit (#61)."""

from asgiref.sync import async_to_sync
from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import transaction
from django.test import TransactionTestCase, override_settings

from config.asgi import app_websocket
from notificaciones.consumers import SIN_SESION
from notificaciones.eventos import cerrar_conexiones, publicar

ORIGEN = (b"origin", b"http://testserver")


@override_settings(ALLOWED_HOSTS=["testserver"])
class AvisosTests(TransactionTestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("ana", password="Clave-Buena-2026")
        self.user.groups.add(Group.objects.get_or_create(name="ALMACEN")[0])
        self.app = app_websocket()

    def cookie_de_sesion(self):
        self.client.force_login(self.user)
        return (b"cookie", f"sessionid={self.client.cookies['sessionid'].value}".encode())

    async def conectar(self, *cabeceras):
        # La app se arma aquí para que tome el ALLOWED_HOSTS de la prueba (en desarrollo es "*")
        com = WebsocketCommunicator(self.app, "/ws/avisos/", headers=list(cabeceras))
        conectado, codigo = await com.connect()
        return com, conectado, codigo

    def test_sin_sesion_se_rechaza(self):
        async def prueba():
            com, conectado, codigo = await self.conectar(ORIGEN)
            self.assertFalse(conectado)
            self.assertEqual(codigo, SIN_SESION)

        async_to_sync(prueba)()

    def test_origen_ajeno_se_rechaza(self):
        cookie = self.cookie_de_sesion()

        async def prueba():
            com, conectado, _ = await self.conectar((b"origin", b"https://otro-sitio.com"), cookie)
            self.assertFalse(conectado)

        async_to_sync(prueba)()

    def test_con_sesion_recibe_los_avisos_de_su_usuario_perfil_y_todos(self):
        cookie = self.cookie_de_sesion()
        uid = self.user.pk

        async def prueba():
            com, conectado, _ = await self.conectar(ORIGEN, cookie)
            self.assertTrue(conectado)
            await sync_publicar("solicitud.devuelta", "abc", usuarios=[uid])
            self.assertEqual(await com.receive_json_from(), {"tipo": "solicitud.devuelta", "id": "abc"})
            await sync_publicar("solicitud.autorizada", 7, perfiles=["ALMACEN"])
            self.assertEqual(await com.receive_json_from(), {"tipo": "solicitud.autorizada", "id": "7"})
            await sync_publicar("catalogo.cambio", 1, todos=True)
            self.assertEqual((await com.receive_json_from())["tipo"], "catalogo.cambio")
            await sync_publicar("otro.perfil", 1, perfiles=["LIDER"])
            self.assertTrue(await com.receive_nothing(timeout=0.2))
            await com.send_json_to({"tipo": "ping"})
            self.assertEqual(await com.receive_json_from(), {"tipo": "pong"})
            await com.disconnect()

        async_to_sync(prueba)()

    def test_un_superusuario_sin_grupo_recibe_lo_del_administrador(self):
        # AUD-139: la cuenta `admin` de la demo. Los permisos ya la cuentan como Administrador (`perfil_de`)
        self.user = get_user_model().objects.create_superuser("jefe", password="Clave-Buena-2026")
        cookie = self.cookie_de_sesion()

        async def prueba():
            com, conectado, _ = await self.conectar(ORIGEN, cookie)
            self.assertTrue(conectado)
            await sync_publicar("solicitud.cambio", 7, perfiles=["LIDER", "DIRECTOR", "ADMIN"])
            self.assertEqual(await com.receive_json_from(), {"tipo": "solicitud.cambio", "id": "7"})
            await sync_publicar("remision.cambio", 7, perfiles=["ALMACEN"])
            self.assertTrue(await com.receive_nothing(timeout=0.2))
            await com.disconnect()

        async_to_sync(prueba)()

    def test_el_servidor_puede_cerrar_las_conexiones_de_un_usuario(self):
        cookie = self.cookie_de_sesion()
        uid = self.user.pk

        async def prueba():
            com, conectado, _ = await self.conectar(ORIGEN, cookie)
            self.assertTrue(conectado)
            from channels.db import database_sync_to_async

            await database_sync_to_async(cerrar_conexiones)(uid)
            salida = await com.receive_output(timeout=1)
            self.assertEqual(salida["type"], "websocket.close")

        async_to_sync(prueba)()

    def test_cerrar_sesion_cierra_solo_el_websocket_de_ese_dispositivo(self):
        from django.test import Client

        uno = self.cookie_de_sesion()
        clave_uno = self.client.cookies["sessionid"].value
        otro = Client()
        otro.force_login(self.user)
        dos = (b"cookie", f"sessionid={otro.cookies['sessionid'].value}".encode())

        async def prueba():
            from channels.db import database_sync_to_async

            from notificaciones.eventos import cerrar_sesion

            a, ok_a, _ = await self.conectar(ORIGEN, uno)
            b, ok_b, _ = await self.conectar(ORIGEN, dos)
            self.assertTrue(ok_a and ok_b)
            await database_sync_to_async(cerrar_sesion)(clave_uno)
            self.assertEqual((await a.receive_output(timeout=1))["type"], "websocket.close")
            self.assertTrue(await b.receive_nothing(timeout=0.3))  # el otro dispositivo sigue conectado
            await b.disconnect()

        async_to_sync(prueba)()

    def test_el_logout_cierra_el_websocket_de_esa_sesion(self):
        cookie = self.cookie_de_sesion()

        async def prueba():
            from channels.db import database_sync_to_async

            com, ok, _ = await self.conectar(ORIGEN, cookie)
            self.assertTrue(ok)
            await database_sync_to_async(self.client.post)("/api/auth/logout/")
            self.assertEqual((await com.receive_output(timeout=1))["type"], "websocket.close")

        async_to_sync(prueba)()

    def test_si_la_transaccion_falla_no_sale_ningun_aviso(self):
        cookie = self.cookie_de_sesion()
        uid = self.user.pk

        async def prueba():
            com, conectado, _ = await self.conectar(ORIGEN, cookie)
            from channels.db import database_sync_to_async

            def publicar_y_fallar():
                try:
                    with transaction.atomic():
                        publicar("no.debe.llegar", 1, usuarios=[uid])
                        raise RuntimeError("se deshace")
                except RuntimeError:
                    pass

            await database_sync_to_async(publicar_y_fallar)()
            self.assertTrue(await com.receive_nothing(timeout=0.2))
            await com.disconnect()

        async_to_sync(prueba)()


async def sync_publicar(*args, **kwargs):
    from channels.db import database_sync_to_async

    await database_sync_to_async(publicar)(*args, **kwargs)


@override_settings(ALLOWED_HOSTS=["testserver"])
class CicloDeSesionTests(TransactionTestCase):
    """AUD-14: el WebSocket sigue a la sesión HTTP aunque el aviso de cierre no haya llegado (Valkey caído)."""

    def setUp(self):
        self.user = get_user_model().objects.create_user("beto", password="Clave-Buena-2026")
        self.user.groups.add(Group.objects.get_or_create(name="OPERATIVO")[0])
        self.app = app_websocket()

    def test_ping_con_sesion_viva_responde_pong_y_con_sesion_borrada_cierra_4401(self):
        self.client.force_login(self.user)
        clave = self.client.cookies["sessionid"].value
        cookie = (b"cookie", f"sessionid={clave}".encode())

        async def prueba():
            from channels.db import database_sync_to_async
            from django.contrib.sessions.models import Session

            com = WebsocketCommunicator(self.app, "/ws/avisos/", headers=[ORIGEN, cookie])
            ok, _ = await com.connect()
            self.assertTrue(ok)
            await com.send_json_to({"tipo": "ping"})
            self.assertEqual(await com.receive_json_from(timeout=1), {"tipo": "pong"})
            # La sesión se borra sin que llegue el aviso de cierre (desactivación con Valkey caído, o vencimiento)
            await database_sync_to_async(lambda: Session.objects.filter(session_key=clave).delete())()
            await com.send_json_to({"tipo": "ping"})
            salida = await com.receive_output(timeout=1)
            self.assertEqual((salida["type"], salida.get("code")), ("websocket.close", SIN_SESION))

        async_to_sync(prueba)()

    def test_sesion_vencida_por_tiempo_cierra_4401(self):
        self.client.force_login(self.user)
        clave = self.client.cookies["sessionid"].value
        cookie = (b"cookie", f"sessionid={clave}".encode())

        async def prueba():
            from datetime import timedelta

            from channels.db import database_sync_to_async
            from django.contrib.sessions.models import Session
            from django.utils import timezone

            com = WebsocketCommunicator(self.app, "/ws/avisos/", headers=[ORIGEN, cookie])
            ok, _ = await com.connect()
            self.assertTrue(ok)
            await database_sync_to_async(
                lambda: Session.objects.filter(session_key=clave).update(
                    expire_date=timezone.now() - timedelta(seconds=1)
                )
            )()
            await com.send_json_to({"tipo": "ping"})
            salida = await com.receive_output(timeout=1)
            self.assertEqual(salida.get("code"), SIN_SESION)

        async_to_sync(prueba)()

    def test_cambio_de_perfil_cierra_y_al_reconectar_entra_a_los_grupos_nuevos(self):
        from cuentas.gestion import editar
        from cuentas.permisos import ADMIN
        from cuentas.pruebas import usuario

        admin = usuario("adm", ADMIN)
        cookie = (b"cookie", f"sessionid={self._login()}".encode())

        async def prueba():
            from channels.db import database_sync_to_async

            com = WebsocketCommunicator(self.app, "/ws/avisos/", headers=[ORIGEN, cookie])
            ok, _ = await com.connect()
            self.assertTrue(ok)
            await database_sync_to_async(lambda: editar(admin, self.user, perfil="ALMACEN"))()
            self.assertEqual((await com.receive_output(timeout=1))["type"], "websocket.close")
            # La sesión vieja se borró: reconectar con ella ya no entra (debe iniciar sesión otra vez)
            com2 = WebsocketCommunicator(self.app, "/ws/avisos/", headers=[ORIGEN, cookie])
            ok2, codigo = await com2.connect()
            self.assertFalse(ok2)
            # Con una sesión nueva entra a los grupos del perfil nuevo
            cookie_nueva = (b"cookie", f"sessionid={await database_sync_to_async(self._login)()}".encode())
            com3 = WebsocketCommunicator(self.app, "/ws/avisos/", headers=[ORIGEN, cookie_nueva])
            self.assertTrue((await com3.connect())[0])
            await database_sync_to_async(lambda: publicar_y_confirmar("perfil_ALMACEN"))()
            self.assertEqual((await com3.receive_json_from(timeout=1))["tipo"], "prueba")
            await com3.disconnect()

        async_to_sync(prueba)()

    def test_desactivar_cierra_todas_sus_sesiones(self):
        from cuentas.gestion import cambiar_estado
        from cuentas.permisos import ADMIN
        from cuentas.pruebas import usuario

        admin = usuario("adm2", ADMIN)
        cookies = [(b"cookie", f"sessionid={self._login()}".encode()) for _ in range(2)]

        async def prueba():
            from channels.db import database_sync_to_async

            conexiones = []
            for c in cookies:
                com = WebsocketCommunicator(self.app, "/ws/avisos/", headers=[ORIGEN, c])
                self.assertTrue((await com.connect())[0])
                conexiones.append(com)
            await database_sync_to_async(lambda: cambiar_estado(admin, self.user, False))()
            for com in conexiones:
                self.assertEqual((await com.receive_output(timeout=1))["type"], "websocket.close")

        async_to_sync(prueba)()

    def _login(self):
        from django.test import Client

        c = Client()
        c.force_login(self.user)
        return c.cookies["sessionid"].value


def publicar_y_confirmar(grupo):
    from asgiref.sync import async_to_sync as a2s
    from channels.layers import get_channel_layer

    a2s(get_channel_layer().group_send)(grupo, {"type": "aviso", "tipo": "prueba", "id": "1"})
