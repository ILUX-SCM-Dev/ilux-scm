@echo off
REM ILUX SCM - modo demostracion con HTTPS (se usa junto con un tunel de Cloudflare)
REM Paso 1: ejecuta este archivo.  Paso 2: en otra terminal, ejecuta  cloudflared tunnel --url http://localhost:8000
cd /d %~dp0
if not exist venv (
  echo Creando entorno virtual...
  python -m venv venv
)
call venv\Scripts\activate
echo Instalando dependencias...
pip install -q -r requirements.txt
REM Configuracion de produccion con una base SQLite local: la demo no necesita Docker (#23)
set DJANGO_SETTINGS_MODULE=config.settings.prod
set DATABASE_URL=sqlite:///db_demo.sqlite3
REM Sin redirigir a HTTPS: el tunel ya llega por HTTPS y asi http://localhost:8000 sigue sirviendo en esta laptop
set ILUX_REDIRIGIR_HTTPS=0
set DJANGO_ALLOWED_HOSTS=.trycloudflare.com,localhost,127.0.0.1
set DJANGO_CSRF_TRUSTED_ORIGINS=https://*.trycloudflare.com
for /f %%i in ('python -c "import secrets;print(secrets.token_urlsafe(50))"') do set DJANGO_SECRET_KEY=%%i
REM El front compilado ya no va en git (#61): se compila si falta (necesita Node 22)
if not exist ..\frontend\dist\index.html (
  pushd ..\frontend
  call npm ci
  call npm run build
  popd
)
python manage.py migrate
python manage.py cargar_demo
python manage.py collectstatic --noinput
echo.
echo Elige una clave para los usuarios de demo (admin, almacen, lider, director, operativo) (minimo 10 caracteres, sin los simbolos & %% ^)
set /p ILUX_CLAVE=Clave: 
python manage.py fijar_claves
if errorlevel 1 (
  echo No se cambio la clave. Vuelve a ejecutar este archivo.
  pause
  exit /b 1
)
echo.
echo ===== App lista en http://localhost:8000 (solo esta laptop). Ahora abre el tunel de Cloudflare. =====
REM Uvicorn (ASGI): sirve tambien los WebSockets de los avisos en vivo (#61)
uvicorn config.asgi:application --host 127.0.0.1 --port 8000 --proxy-headers
