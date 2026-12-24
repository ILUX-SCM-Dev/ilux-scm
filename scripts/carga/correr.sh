#!/usr/bin/env bash
# Prueba de carga local: levanta la imagen de producción con los recursos de DigitalOcean y corre Locust contra ella.
#   scripts/carga/correr.sh <usuarios> <minutos> <carpeta de resultados>
# Todo va en contenedores propios (scm_carga_*), que se borran al terminar. Ver docs/operacion/carga.md
# Antes, una vez: python -m venv venv-carga && venv-carga/bin/pip install -r scripts/carga/requirements.txt
set -euo pipefail
USUARIOS="${1:-50}"; MINUTOS="${2:-15}"; SALIDA="${3:?falta la carpeta de resultados}"
RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PUERTO=8070
mkdir -p "$SALIDA"
# Git Bash en Windows: las rutas de aquí se pasan a las de Windows, y las de dentro del contenedor no se tocan
if command -v cygpath >/dev/null; then RAIZ="$(cygpath -m "$RAIZ")"; SALIDA="$(cygpath -m "$SALIDA")"; export MSYS_NO_PATHCONV=1; fi

limpiar() { docker rm -f scm_carga_app scm_carga_pg scm_carga_valkey >/dev/null 2>&1 || true; docker network rm scm_carga >/dev/null 2>&1 || true; }
trap 'limpiar; [ -z "${MIDE:-}" ] || kill "$MIDE" 2>/dev/null || true' EXIT
limpiar

(cd "$RAIZ" && docker build -q -t scm-carga .)
docker network create scm_carga >/dev/null
# El PostgreSQL gestionado más pequeño: 1 CPU, 1 GiB y 25 conexiones, de las que 3 son del proveedor
docker run -d --name scm_carga_pg --network scm_carga --cpus=1 --memory=1g -e POSTGRES_USER=scm -e POSTGRES_PASSWORD=carga \
  -e POSTGRES_DB=scm postgres:17 -c max_connections="${CONEXIONES:-25}" >/dev/null
docker run -d --name scm_carga_valkey --network scm_carga --cpus=1 --memory=512m valkey/valkey:8 >/dev/null
until docker exec scm_carga_pg pg_isready -U scm -d scm -h 127.0.0.1 >/dev/null 2>&1; do sleep 1; done

BD=(-e VALKEY_URL=redis://scm_carga_valkey:6379/0 -e DJANGO_SECRET_KEY=solo-carga -e DATABASE_URL=postgres://scm:carga@scm_carga_pg/scm)
admin() { docker run --rm --network scm_carga "${BD[@]}" -e DJANGO_SETTINGS_MODULE=config.settings.dev scm-carga python manage.py "$@"; }
admin migrate -v0
admin datos_sinteticos --volumen "${VOLUMEN:-300}"
# Un catálogo del tamaño de uno real: es lo que más pesa en el paquete que baja cada celular
admin shell -v0 -c "
from catalogo.models import Grupo, Material
g = [Grupo.objects.get_or_create(nombre=f'Grupo {i}')[0] for i in range(25)]
Material.objects.bulk_create(Material(codigo=f'CG-{i:05}', nombre=f'Material de prueba de carga número {i} de 1/2 pulgada', grupo=g[i % 25], unidad='UNIDAD', tipo='MATERIAL') for i in range(${CATALOGO:-3000}))"

# La máquina de App Platform (D24): 1 CPU y 1 GiB. Sin proxy delante, así que las cookies van sin «Secure»
docker run -d --name scm_carga_app --network scm_carga --cpus="${CPUS:-1}" --memory="${MEMORIA:-1g}" -p $PUERTO:8080 "${BD[@]}" \
  -e DJANGO_ALLOWED_HOSTS=localhost -e DJANGO_CSRF_TRUSTED_ORIGINS=http://localhost:$PUERTO -e SCM_DETRAS_DE_PROXY=0 \
  -e SCM_CABECERA_IP=do-connecting-ip -e SCM_BD_CONEXIONES="${SCM_BD_CONEXIONES:-5}" scm-carga >/dev/null
until curl -sf localhost:$PUERTO/api/salud/ >/dev/null; do sleep 1; done

echo "hora,contenedor,cpu,memoria" >"$SALIDA/recursos.csv"
(while :; do docker stats --no-stream --format "$(date +%T),{{.Name}},{{.CPUPerc}},{{.MemUsage}}" scm_carga_app scm_carga_pg scm_carga_valkey; sleep 5; done >>"$SALIDA/recursos.csv" 2>/dev/null) &
MIDE=$!

SEG=$((MINUTOS * 60))
RAFAGAS="${RAFAGAS:-$((SEG * 2 / 5)),$((SEG * 3 / 4))}" CLAVE_ADMIN="${CLAVE_ADMIN:-Ilux2026*}" \
  "${LOCUST:-locust}" -f "$RAIZ/scripts/carga/locustfile.py" --headless --host "http://localhost:$PUERTO" \
  -u "$USUARIOS" -r 1 -t "${MINUTOS}m" --stop-timeout 20 --csv "$SALIDA/locust" --html "$SALIDA/informe.html" --only-summary || true

docker logs scm_carga_app >"$SALIDA/app.log" 2>&1
docker exec scm_carga_pg psql -U scm -Atc "select 'solicitudes', count(*) from solicitudes_solicitud union all select 'remisiones', count(*) from remisiones_remision union all select 'recepciones', count(*) from recepcion_recepcion union all select 'tamaño de la base', pg_database_size('scm')" | tee "$SALIDA/base.txt"
admin shell -v0 -c "$(cat "$RAIZ/scripts/carga/consistencia.py")" 2>&1 | tee "$SALIDA/consistencia.txt"
