"""D26: lo que la configuración de producción garantiza, y que ninguna ruta de la API quede abierta por descuido."""

import json
import os
import re
import subprocess
import sys

from django.conf import settings
from django.test import SimpleTestCase, TestCase
from django.urls import get_resolver
from rest_framework.test import APIClient

CODIGO = """
import json, django
django.setup()
from django.conf import settings as s
from django.test import Client
c = Client(HTTP_HOST="scm.ejemplo.com")
r = c.get("/api/auth/csrf/", secure=True)
http = c.get("/solicitudes")
print(json.dumps({
    "debug": s.DEBUG, "sesion": [s.SESSION_COOKIE_SECURE, s.SESSION_COOKIE_HTTPONLY, s.SESSION_COOKIE_SAMESITE],
    "csrf": [r.cookies["csrftoken"]["secure"], r.cookies["csrftoken"]["samesite"]],
    "hsts": r.headers.get("Strict-Transport-Security"), "http": [http.status_code, http.headers.get("Location")],
    "csp": r.headers.get("Content-Security-Policy"), "marcos": r.headers.get("X-Frame-Options"),
    "clave": s.PASSWORD_HASHERS[0], "limites": s.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"],
}))
"""
ENTORNO = {
    "DJANGO_SETTINGS_MODULE": "config.settings.prod",
    "DJANGO_SECRET_KEY": "solo-para-la-prueba",
    "DATABASE_URL": "postgres://u:c@localhost/no_se_usa",
    "DJANGO_ALLOWED_HOSTS": "scm.ejemplo.com",
}


def arrancar(**cambios):
    """Arranca Django aparte con la configuración de producción. Un cambio en None quita la variable."""
    propias = ("DJANGO_", "SCM_", "ILUX_", "DATABASE_", "VALKEY_")
    limpio = {k: v for k, v in os.environ.items() if not k.startswith(propias)}
    entorno = limpio | {k: v for k, v in (ENTORNO | cambios).items() if v is not None}
    return subprocess.run(  # noqa: S603
        [sys.executable, "-c", CODIGO], cwd=settings.BASE_DIR, env=entorno, capture_output=True, text=True, timeout=60
    )


class ConfiguracionDeProduccionTests(SimpleTestCase):
    def test_cookies_https_y_limites(self):
        r = arrancar(DJANGO_DEBUG="1")  # aunque alguien la deje puesta
        self.assertEqual(r.returncode, 0, r.stderr[-500:])
        d = json.loads(r.stdout.splitlines()[-1])
        self.assertFalse(d["debug"])
        self.assertEqual(d["sesion"], [True, True, "Lax"])
        self.assertEqual(d["csrf"], [True, "Lax"])
        self.assertRegex(d["hsts"], r"^max-age=(\d{5,}); includeSubDomains")
        self.assertEqual(d["http"], [301, "https://scm.ejemplo.com/solicitudes"])
        self.assertIn("script-src 'self'", d["csp"])
        self.assertIn("frame-ancestors 'none'", d["csp"])
        self.assertEqual(d["marcos"], "DENY")
        self.assertIn("Argon2", d["clave"])
        self.assertTrue(all(d["limites"][k] for k in ("anon", "user", "login")))

    def test_sin_lo_sensible_no_arranca(self):
        for falta in ("DJANGO_SECRET_KEY", "DATABASE_URL", "DJANGO_ALLOWED_HOSTS"):
            with self.subTest(falta=falta):
                r = arrancar(**{falta: None})
                self.assertNotEqual(r.returncode, 0)
                self.assertIn(falta, r.stderr)


def rutas(patrones, antes=""):
    for p in patrones:
        ruta = antes + str(p.pattern)
        if hasattr(p, "url_patterns"):
            yield from rutas(p.url_patterns, ruta)
        else:
            yield ruta


class NadaQuedaAbiertoTests(TestCase):
    # Lo único que responde sin sesión, y por qué
    ABIERTAS = {
        "api/salud/",  # el monitoreo
        "api/auth/csrf/",  # antes de iniciar sesión
        "api/auth/login/",
        "api/auth/logout/",  # cerrar una sesión ya vencida no puede fallar
        "api/configuracion/publica/",  # nombre y color en la pantalla de inicio
        "api/configuracion/logo/",  # solo verlo
    }

    def test_sin_sesion_toda_la_api_responde_401(self):
        vistas = 0
        for ruta in rutas(get_resolver().url_patterns):
            if not ruta.startswith("api/") or "format" in ruta or ruta in self.ABIERTAS:
                continue
            url = "/" + re.sub(r"\(\?P<\w+>[^)]+\)|<uuid:\w+>|<(\w+:)?\w+>", self.ejemplo, ruta)
            url = url.replace("^", "").replace("$", "")
            for metodo in ("get", "post", "patch", "put", "delete"):
                r = getattr(APIClient(), metodo)(url, {}, format="json")
                self.assertEqual(r.status_code, 401, f"{metodo.upper()} {url}")
                vistas += 1
        self.assertGreater(vistas, 250)  # si el recorrido dejara de encontrar rutas, la prueba no diría nada

    @staticmethod
    def ejemplo(m):
        return "0190a1b2-0000-7000-8000-000000000001" if "uuid" in m.group(0) else "1"

    def test_el_logo_solo_se_ve_sin_sesion(self):
        for metodo in ("put", "delete"):
            self.assertEqual(getattr(APIClient(), metodo)("/api/configuracion/logo/").status_code, 401)
