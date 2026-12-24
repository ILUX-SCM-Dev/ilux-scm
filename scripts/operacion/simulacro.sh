#!/usr/bin/env bash
# Simulacro completo en el computador: datos sintéticos → inventario → respaldo cifrado → base nueva → comparar.
# Usa el PostgreSQL de docker compose y dos bases propias, scm_simulacro_a y scm_simulacro_b, que borra al terminar.
#   scripts/operacion/simulacro.sh [--conservar]
source "$(dirname "${BASH_SOURCE[0]}")/comun.sh"

AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RAIZ="$(cd "$AQUI/../.." && pwd)"
PY="$RAIZ/backend/venv/bin/python"
[ -x "$PY" ] || PY="$RAIZ/backend/venv/Scripts/python"
SERVIDOR=postgres://scm:scm_local@localhost:5432 # la clave local de docker-compose.yml
TMP="$(mktemp -d)"
export PYTHONUTF8=1

sql() { (cd "$RAIZ" && docker compose exec -T db psql -U scm -d postgres -qc "$1"); }
borrar() { sql "DROP DATABASE IF EXISTS scm_simulacro_$1 WITH (FORCE)" 2>/dev/null; }
en() { (cd "$RAIZ/backend" && DATABASE_URL="$SERVIDOR/scm_simulacro_$1" "$PY" manage.py "${@:2}"); }
limpiar() { rm -rf "$TMP"; [ "${CONSERVAR:-0}" = 1 ] || { borrar a; borrar b; }; }
trap limpiar EXIT
paso() { echo; echo "== $1 (segundo $SECONDS)"; }

[ "${1:-}" = --conservar ] && CONSERVAR=1
INV="$(ruta "$TMP/antes.json")"

paso "Base de origen con datos sintéticos"
borrar a; borrar b
sql "CREATE DATABASE scm_simulacro_a"; sql "CREATE DATABASE scm_simulacro_b"
en a migrate -v0
en a datos_sinteticos
en a inventario_integridad --salida "$INV"

paso "Respaldo cifrado"
openssl rand -base64 32 >"$TMP/clave"
COPIA=$(DATABASE_URL="$SERVIDOR/scm_simulacro_a" CLAVE_RESPALDO_ARCHIVO="$TMP/clave" "$AQUI/respaldar.sh" "$TMP")
echo "$(basename "$COPIA"): $(($(wc -c <"$COPIA") / 1024)) KB"

paso "Restauración en una base nueva"
DESDE=$SECONDS
DESTINO_URL="$SERVIDOR/scm_simulacro_b" CLAVE_RESPALDO_ARCHIVO="$TMP/clave" "$AQUI/restaurar.sh" "$COPIA"
en b migrate --check
en b inventario_integridad --comparar "$INV"
en b diagnosticar_firmas
echo "Restaurar y comprobar tardó $((SECONDS - DESDE)) s"

paso "Lo que NO debe pasar"
if DESTINO_URL="$SERVIDOR/scm_simulacro_b" CLAVE_RESPALDO_ARCHIVO="$TMP/clave" "$AQUI/restaurar.sh" "$COPIA" 2>&1; then
  fallar "restauró encima de una base con datos"
fi
cp "$COPIA" "$TMP/rota.dump.enc"; cp "$COPIA.sha256" "$TMP/rota.dump.enc.sha256"; echo x >>"$TMP/rota.dump.enc"
if DESTINO_URL="$SERVIDOR/scm_simulacro_b" "$AQUI/restaurar.sh" "$TMP/rota.dump.enc" 2>&1; then
  fallar "aceptó una copia dañada"
fi
if DATABASE_URL="$SERVIDOR/scm_simulacro_a" "$AQUI/respaldar.sh" --sin-cifrar "$RAIZ/respaldo" 2>&1; then
  fallar "guardó un respaldo dentro del repositorio público"
fi
rmdir "$RAIZ/respaldo" 2>/dev/null || true

paso "SIMULACRO CORRECTO"
