"""Configuración del proyecto ILUX SCM (Sistema de Control de Materiales)."""

import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "django-insecure-solo-para-desarrollo-cambiar-en-produccion")
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
# En desarrollo se acepta cualquier host para poder probar desde el celular en la misma red.
ALLOWED_HOSTS = ["*"] if DEBUG else os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost").split(",")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "cuentas",
    "catalogo",
    "remisiones",
]

MIDDLEWARE = [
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

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

# Argon2 para las claves nuevas; las guardadas con PBKDF2 se pasan a Argon2 solas en el siguiente inicio de sesión
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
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
DETRAS_DE_PROXY = os.environ.get("ILUX_DETRAS_DE_PROXY", "0") == "1"
if DETRAS_DE_PROXY or DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
if DETRAS_DE_PROXY:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    # Pide HTTPS siempre. La demo con túnel lo apaga (ILUX_REDIRIGIR_HTTPS=0) para abrir http://localhost
    SECURE_SSL_REDIRECT = os.environ.get("ILUX_REDIRIGIR_HTTPS", "1") == "1"
    SECURE_HSTS_SECONDS = int(os.environ.get("ILUX_HSTS_SEGUNDOS", "86400"))  # 1 día; subirlo con el dominio final
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    # "preload" compromete el dominio en los navegadores: solo se pide con el dominio definitivo (#9)
    SILENCED_SYSTEM_CHECKS = ["security.W021"]
CSRF_TRUSTED_ORIGINS = [o for o in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if o]

# ---- Sesión (D26, issue #62) ----
# La sesión vive en una cookie HttpOnly (el JavaScript no la puede leer) y vence SESION_HORAS después de iniciarla,
# se use o no. No hay cierre por inactividad (decisión del 14 dic). Al vencer, el celular pide iniciar sesión de nuevo;
# lo hecho sin señal sigue guardado en el celular y se envía al volver a entrar.
SESION_HORAS = int(os.environ.get("ILUX_SESION_HORAS", "12"))
SESSION_COOKIE_AGE = SESION_HORAS * 3600
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = False  # la PWA lee el token CSRF de esta cookie para mandarlo en la cabecera X-CSRFToken
CSRF_FAILURE_VIEW = "cuentas.api.csrf_fallido"

# Si se define, el QR del PDF apunta a este dominio (ej. https://scm.ilux.com.co).
URL_PUBLICA = os.environ.get("ILUX_URL_PUBLICA", "")

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["cuentas.autenticacion.SesionConCookie"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 50,
    "EXCEPTION_HANDLER": "remisiones.api_errors.manejador",
    # Límite de peticiones (D26). Por IP sin sesión y por usuario con sesión; "login" es por IP en el inicio de sesión.
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {"anon": "120/min", "user": "600/min", "login": "30/min"},
}

# Las pruebas hacen cientos de peticiones seguidas desde la misma IP: ahí el límite no aplica
# (las pruebas del límite lo fijan ellas mismas).
if sys.argv[1:2] == ["test"]:
    REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"] = {"anon": None, "user": None, "login": None}
