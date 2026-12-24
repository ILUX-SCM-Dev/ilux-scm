#!/usr/bin/env bash
# Copia completa y cifrada de la base (D25). Uso:
#   DATABASE_URL=postgres://… CLAVE_RESPALDO_ARCHIVO=/ruta/clave.txt scripts/operacion/respaldar.sh /carpeta/destino
# Con --sin-cifrar no cifra: solo para datos de prueba. Ver docs/operacion/respaldos.md
source "$(dirname "${BASH_SOURCE[0]}")/comun.sh"

CIFRAR=1
[ "${1:-}" = --sin-cifrar ] && { CIFRAR=0; shift; }
DESTINO="${1:-}"
[ -n "$DESTINO" ] || fallar "falta la carpeta de destino"
[ -n "${DATABASE_URL:-}" ] || fallar "falta DATABASE_URL"
if [ $CIFRAR = 1 ]; then
  [ -s "${CLAVE_RESPALDO_ARCHIVO:-}" ] || fallar "falta CLAVE_RESPALDO_ARCHIVO, el archivo con la clave de cifrado"
fi
umask 077 # solo quien lo hizo puede leerlo
mkdir -p "$DESTINO"
DESTINO="$(cd "$DESTINO" && pwd -P)"
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd -P)"
case "$DESTINO/" in "$REPO"/*) fallar "el repositorio es público: guarda el respaldo en otra carpeta" ;; esac

NOMBRE="$DESTINO/scm-$(date +%Y%m%d-%H%M%S).dump"
[ $CIFRAR = 1 ] && NOMBRE="$NOMBRE.enc"
trap 'rm -f "$NOMBRE.parcial"' EXIT # un respaldo a medias no queda con nombre de respaldo
ORDEN='pg_dump --format=custom --no-owner --no-privileges "$URL"'
if [ $CIFRAR = 1 ]; then
  pg "$DATABASE_URL" "$ORDEN" |
    openssl enc -aes-256-cbc -pbkdf2 -iter 600000 -salt -pass "file:$(ruta "$CLAVE_RESPALDO_ARCHIVO")" -out "$NOMBRE.parcial"
else
  pg "$DATABASE_URL" "$ORDEN" >"$NOMBRE.parcial"
fi
mv "$NOMBRE.parcial" "$NOMBRE"
huella_archivo "$NOMBRE" >"$NOMBRE.sha256"
echo "$NOMBRE"
