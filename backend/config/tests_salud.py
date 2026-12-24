"""AUD-67: la plataforma puede preguntar si la app está viva, y no la saca de servicio si solo se cae Valkey."""

from unittest import mock

from django.test import TestCase, override_settings

from config import salud

IP_INTERNA = "10.244.7.12:8080"
PLATAFORMA = "/api/salud/app/"


@override_settings(ALLOWED_HOSTS=["scm.ejemplo.com"], SECURE_SSL_REDIRECT=True)
class ChequeoDeLaPlataformaTests(TestCase):
    def pedir(self, ruta, host=IP_INTERNA, **kw):
        return self.client.get(ruta, headers={"host": host}, **kw)

    def test_responde_por_la_ip_interna_y_sin_https(self):
        r = self.pedir(PLATAFORMA)
        self.assertEqual((r.status_code, r.json()), (200, {"ok": True}))

    def test_lo_demas_sigue_rechazando_un_servidor_desconocido(self):
        for ruta in ("/api/salud/", "/api/auth/csrf/", "/api/salud/app", "/"):
            self.assertEqual(self.pedir(ruta).status_code, 400, ruta)

    def test_sin_cache_la_app_sigue_en_servicio_y_el_monitoreo_avisa(self):
        with mock.patch.object(salud.cache, "set", side_effect=ConnectionError):
            self.assertEqual(self.pedir(PLATAFORMA).status_code, 200)
            r = self.pedir("/api/salud/", host="scm.ejemplo.com", secure=True)
        self.assertEqual((r.status_code, r.json()), (503, {"ok": False, "base_de_datos": True, "cache": False}))

    def test_sin_base_de_datos_dice_que_no(self):
        with mock.patch.object(salud.connection, "cursor", side_effect=ConnectionError):
            self.assertEqual(self.pedir(PLATAFORMA).status_code, 503)
