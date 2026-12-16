@echo off
REM ILUX SCM - arranque en un solo paso (Windows)
cd /d %~dp0
if not exist venv (
  echo Creando entorno virtual...
  python -m venv venv
)
call venv\Scripts\activate
echo Instalando dependencias...
pip install -q -r requirements.txt -r requirements-dev.txt
REM PostgreSQL y Valkey de desarrollo (#23): necesita Docker Desktop abierto
docker compose -f ..\docker-compose.yml up -d --wait
if errorlevel 1 (
  echo Abre Docker Desktop y vuelve a ejecutar este archivo.
  pause
  exit /b 1
)
REM El front compilado ya no va en git (#61): se compila si falta (necesita Node 22)
if not exist ..\frontend\dist\index.html (
  pushd ..\frontend
  call npm ci
  call npm run build
  popd
)
python manage.py migrate
python manage.py cargar_demo
echo.
echo ===== App lista en http://localhost:8000  (usuarios admin, almacen, lider, director, operativo  clave: Ilux2026*) =====
python manage.py runserver 0.0.0.0:8000
