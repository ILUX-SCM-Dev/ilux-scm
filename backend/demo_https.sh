#!/usr/bin/env bash
# ILUX SCM - modo demostración con HTTPS (se usa junto con un túnel de Cloudflare)
# Paso 1: ./demo_https.sh   Paso 2: en otra terminal, cloudflared tunnel --url http://localhost:8000
cd "$(dirname "$0")"
[ -d venv ] || python3 -m venv venv
. venv/bin/activate
pip install -q -r requirements.txt
# Configuración de producción con una base SQLite local: la demo no necesita Docker (#23)
export DJANGO_SETTINGS_MODULE=config.settings.prod DATABASE_URL=sqlite:///db_demo.sqlite3
# Sin redirigir a HTTPS: el túnel ya llega por HTTPS y así http://localhost:8000 sigue sirviendo en esta máquina
export ILUX_REDIRIGIR_HTTPS=0
export DJANGO_ALLOWED_HOSTS=".trycloudflare.com,localhost,127.0.0.1"
export DJANGO_CSRF_TRUSTED_ORIGINS="https://*.trycloudflare.com"
export DJANGO_SECRET_KEY="$(python -c 'import secrets;print(secrets.token_urlsafe(50))')"
# El front compilado ya no va en git (#61): se compila si falta (necesita Node 22)
[ -f ../frontend/dist/index.html ] || (cd ../frontend && npm ci && npm run build) || { echo "No se pudo compilar el front."; exit 1; }
python manage.py migrate
python manage.py cargar_demo
python manage.py collectstatic --noinput
read -rsp "Clave para los usuarios de demo: admin, almacen, lider, director, operativo (mínimo 10 caracteres): " ILUX_CLAVE; echo
export ILUX_CLAVE
python manage.py fijar_claves || exit 1
echo "===== App lista en http://localhost:8000 (solo esta máquina). Ahora abre el túnel de Cloudflare. ====="
# Uvicorn (ASGI): sirve también los WebSockets de los avisos en vivo (#61)
uvicorn config.asgi:application --host 127.0.0.1 --port 8000 --proxy-headers
