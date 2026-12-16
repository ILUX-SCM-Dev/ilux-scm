#!/usr/bin/env bash
# ILUX SCM - arranque en un solo paso (Linux / macOS)
cd "$(dirname "$0")"
[ -d venv ] || python3 -m venv venv
. venv/bin/activate
pip install -q -r requirements.txt -r requirements-dev.txt
# PostgreSQL y Valkey de desarrollo (#23): necesita Docker
docker compose -f ../docker-compose.yml up -d --wait || { echo "Abre Docker y vuelve a intentar."; exit 1; }
# El front compilado ya no va en git (#61): se compila si falta (necesita Node 22)
[ -f ../frontend/dist/index.html ] || (cd ../frontend && npm ci && npm run build) || { echo "No se pudo compilar el front."; exit 1; }
python manage.py migrate
python manage.py cargar_demo
echo "===== App lista en http://localhost:8000  (usuarios admin, almacen, lider, director, operativo  clave: Ilux2026*) ====="
python manage.py runserver 0.0.0.0:8000
