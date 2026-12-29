"""Configuración común del SCM (issue #23). Cada entorno la completa:

- dev.py: desarrollo con Docker Compose (PostgreSQL y Valkey en localhost). Es la que usa manage.py.
- test.py: pruebas (python manage.py test). Igual que dev, con caché en memoria y sin límite de peticiones.
- prod.py: producción y demo con túnel. Sin valores por defecto para lo sensible.

Todo lo que cambia entre entornos o es secreto sale de variables de entorno (D26).
"""

import os
import tempfile
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent.parent  # backend/


def var_scm(nombre, defecto=""):
    """Variable opcional del producto: SCM_<nombre>. Acepta el nombre viejo ILUX_<nombre> mientras se cambian los
    entornos (#63, D20: nada del cliente en el código)."""
    return os.environ.get(f"SCM_{nombre}", os.environ.get(f"ILUX_{nombre}", defecto))


def env(nombre, defecto=None):
    """Lee una variable de entorno; si falta y no tiene valor por defecto, la app no arranca."""
    valor = os.environ.get(nombre, defecto)
    if valor is None:
        raise ImproperlyConfigured(f"Falta la variable de entorno {nombre}")
    return valor


SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env("DJANGO_DEBUG", "0") == "1"
# En desarrollo se acepta cualquier host para poder probar desde el celular en la misma red.
ALLOWED_HOSTS = ["*"] if DEBUG else os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost").split(",")

INSTALLED_APPS = [
    # daphne de primero: así "manage.py runserver" sirve ASGI con WebSockets en desarrollo (#61)
    "daphne",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    # Módulos de D23 (ADR 0001). Los vacíos se llenan en su issue.
    "cuentas",
    "configuracion",
    "catalogo",
    "proyectos",
    "solicitudes",
    "remisiones",
    "recepcion",
    "notificaciones",
    "auditoria",
    "reportes",
    "sincronizacion",
]

MIDDLEWARE = [
    "config.salud.SaludParaLaPlataforma",  # antes de revisar el nombre del servidor (AUD-67)
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",  # sirve /static/ (admin) sin depender de runserver
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "remisiones.seguridad.CabecerasSeguridad",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# ASGI: API REST, WebSockets, estáticos y la PWA en un solo servidor (D23, ADR 0003)
ASGI_APPLICATION = "config.asgi.application"
WSGI_APPLICATION = "config.wsgi.application"  # sin WebSockets; queda solo por compatibilidad

# PostgreSQL en todos los entornos (ADR 0002): SQLite ignora select_for_update, que protege los consecutivos.
# conn_max_age=0: con ASGI cada petición puede ir en otro hilo; en producción se usa un pool (prod.py).
DATABASES = {"default": dj_database_url.parse(env("DATABASE_URL"), conn_max_age=0)}

# TLS verificado (D26, ADR 0002): con `sslmode=require` la conexión va cifrada, pero nadie comprueba con quién se está
# hablando. Con el certificado de la autoridad (texto PEM) se comprueba también que el servidor sea el correcto.
CERTIFICADO_BD = os.environ.get("DATABASE_CA_CERT", "").strip()
if CERTIFICADO_BD:
    if "-----BEGIN CERTIFICATE-----" not in CERTIFICADO_BD:
        raise ImproperlyConfigured("DATABASE_CA_CERT no es un certificado PEM")
    _ca = Path(tempfile.mkdtemp(prefix="scm-ca-")) / "ca.pem"  # libpq solo lo recibe en un archivo
    _ca.write_text(CERTIFICADO_BD + "\n", encoding="ascii")
    _tls = DATABASES["default"].setdefault("OPTIONS", {})
    # verify-ca (sin comprobar el nombre) solo si la URL lo pide: algunos nombres privados no están en el certificado
    _tls |= {"sslmode": "verify-ca" if _tls.get("sslmode") == "verify-ca" else "verify-full", "sslrootcert": str(_ca)}

# Valkey (compatible con Redis): caché compartida por todos los procesos. La usan el bloqueo por intentos fallidos
# y el límite de peticiones; sin ella, cada proceso contaría aparte. Desde #61 también la capa de Channels.
VALKEY_URL = os.environ.get("VALKEY_URL", "")
if VALKEY_URL:
    # CacheTolerante: si Valkey se cae, la API sigue (sin límite de peticiones ni bloqueo por intentos mientras
    # tanto) en vez de responder 500 a todo. Tiempos cortos para que una caída no vuelva lenta cada petición.
    CACHES = {
        "default": {
            "BACKEND": "config.cache_tolerante.CacheTolerante",
            "LOCATION": VALKEY_URL,
            "OPTIONS": {"socket_connect_timeout": 1, "socket_timeout": 1},
        }
    }
else:  # demo con túnel en un solo proceso
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

# Capa de Channels: reparte los avisos en vivo entre todos los procesos del servidor (D22). Sin Valkey (demo con
# túnel, un solo proceso) basta la capa en memoria.
if VALKEY_URL:
    # Cada canal espera mensajes de a 5 segundos y el cliente de Redis también se rinde a los 5: al empatar, el canal
    # sin mensajes se caía (AUD-80). El límite tiene que ser mayor que esa espera.
    CHANNEL_LAYERS = {
        "default": {
            "BACKEND": "channels_redis.core.RedisChannelLayer",
            "CONFIG": {"hosts": [{"address": VALKEY_URL, "socket_timeout": 10}]},
        }
    }
else:
    CHANNEL_LAYERS = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}

# Argon2 para las claves nuevas; las guardadas con PBKDF2 se pasan a Argon2 solas en el siguiente inicio de sesión
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "cuentas.validadores.NoEsElNombreValidator"},  # D33: se puede usar el nombre, pero no solo el nombre
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "es-co"
TIME_ZONE = "America/Bogota"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATIC_ROOT.mkdir(exist_ok=True)  # evita el aviso de whitenoise antes del primer collectstatic
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Las firmas se guardan aquí y NO se sirven públicamente: solo por la API autenticada.
MEDIA_ROOT = BASE_DIR / "media"

# Carpeta del front compilado (npm run build). Django lo sirve en "/".
FRONTEND_DIST = BASE_DIR.parent / "frontend" / "dist"

# Detrás de un túnel o proxy HTTPS (Cloudflare, App Platform): el proxy termina el HTTPS y avisa con
# X-Forwarded-Proto. Sin esto, el QR del PDF y el inicio de sesión usarían http://. En desarrollo también se
# confía en esa cabecera: la pone el servidor de Vite (npm run dev:https) para probar desde el celular.
DETRAS_DE_PROXY = var_scm("DETRAS_DE_PROXY", "0") == "1"
if DETRAS_DE_PROXY or DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
if DETRAS_DE_PROXY:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    # Pide HTTPS siempre. La demo con túnel lo apaga (SCM_REDIRIGIR_HTTPS=0) para abrir http://localhost
    SECURE_SSL_REDIRECT = var_scm("REDIRIGIR_HTTPS", "1") == "1"
    SECURE_REDIRECT_EXEMPT = [r"^api/salud/$"]  # el chequeo de salud del proveedor entra por HTTP interno
    SECURE_HSTS_SECONDS = int(var_scm("HSTS_SEGUNDOS", "86400"))  # 1 día; subirlo con el dominio final
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    # "preload" compromete el dominio en los navegadores: solo se pide con el dominio definitivo (#9)
    SILENCED_SYSTEM_CHECKS = ["security.W021"]
CSRF_TRUSTED_ORIGINS = [o for o in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if o]

# ---- Sesión (D26, issue #62) ----
# La sesión vive en una cookie HttpOnly (el JavaScript no la puede leer) y vence SESION_HORAS después de iniciarla,
# se use o no. No hay cierre por inactividad (decisión del 14 dic). Al vencer, el celular pide iniciar sesión de nuevo;
# lo hecho sin señal sigue guardado en el celular y se envía al volver a entrar.
# La duración real la fija el administrador en la configuración de la empresa (#63, máximo 24 h); este es solo el
# tope de la cookie para sesiones creadas sin pasar por el inicio de sesión (por ejemplo, el /admin)
SESSION_COOKIE_AGE = 12 * 3600
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = False  # la PWA lee el token CSRF de esta cookie para mandarlo en la cabecera X-CSRFToken
CSRF_FAILURE_VIEW = "cuentas.api.csrf_fallido"

# Si se define, el QR del PDF apunta a este dominio (ej. https://scm.empresa.com.co).
URL_PUBLICA = var_scm("URL_PUBLICA", "")

# Cabecera donde el proveedor pone la IP del cliente (AUD-61, config/red.py). Vacía: la IP de la conexión.
# Solo se define si toda petición pasa por ese proveedor: quien llegue directo a la app también puede inventársela.
CABECERA_IP = var_scm("CABECERA_IP", "")

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["cuentas.autenticacion.SesionConCookie"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_PARSER_CLASSES": [
        "config.entrada.ObjetoJson",
        "rest_framework.parsers.FormParser",
        "rest_framework.parsers.MultiPartParser",
    ],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 50,
    "EXCEPTION_HANDLER": "remisiones.api_errors.manejador",
    # Límite de peticiones (D26). Por IP sin sesión y por usuario con sesión; "login" es por IP en el inicio de sesión.
    # "publica", también por IP, es solo para el nombre, el logo y el token CSRF (AUD-91).
    "DEFAULT_THROTTLE_CLASSES": [
        "config.red.LimiteAnonimo",
        "config.red.LimiteUsuario",
    ],
    "DEFAULT_THROTTLE_RATES": {"anon": "120/min", "user": "600/min", "login": "30/min", "publica": "600/min"},
}


# Registro: los avisos que no se pudieron enviar (AUD-07) y demás eventos de la app salen por consola, que es lo que
# recogen Docker y DigitalOcean. Sin esto Python solo mostraría los errores sin formato.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"simple": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"}},
    "handlers": {"consola": {"class": "logging.StreamHandler", "formatter": "simple"}},
    "loggers": {
        "scm": {"handlers": ["consola"], "level": "INFO", "propagate": False},
        # Los errores 500, con su traza (AUD-70). De fábrica Django solo los escribe con DEBUG; en producción los manda
        # por correo, que aquí no está configurado: se perdían
        "django": {"handlers": ["consola"], "level": "INFO", "propagate": False},
    },
}
