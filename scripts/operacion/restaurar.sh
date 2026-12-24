#!/usr/bin/env bash
# Restaura una copia de respaldar.sh en una base VACÍA. Uso:
#   DESTINO_URL=postgres://… CLAVE_RESPALDO_ARCHIVO=/ruta/clave.txt scripts/operacion/restaurar.sh copia.dump.enc
# Nunca borra ni reemplaza: si la base ya tiene tablas, no hace nada. Ver docs/operacion/respaldos.md
source "$(dirname "${BASH_SOURCE[0]}")/comun.sh"

ARCHIVO="${1:-}"
[ -s "$ARCHIVO" ] || fallar "falta el archivo del respaldo, o está vacío"
[ -n "${DESTINO_URL:-}" ] || fallar "falta DESTINO_URL, la base donde se restaura"
[ -s "$ARCHIVO.sha256" ] || fallar "falta $ARCHIVO.sha256: sin él no se sabe si la copia está completa"
[ "$(huella_archivo "$ARCHIVO")" = "$(tr -d ' \r\n' <"$ARCHIVO.sha256")" ] || fallar "la copia está dañada: su huella no coincide"

TABLAS=$(pg "$DESTINO_URL" 'psql "$URL" -Atqc "select count(*) from pg_tables where schemaname = '"'public'"'"' </dev/null | tr -d '\r')
[ "$TABLAS" = 0 ] || fallar "la base de destino ya tiene $TABLAS tablas. Restaura en una base nueva y vacía"

# Todo o nada: si algo falla, la base queda vacía como estaba
ORDEN='pg_restore --no-owner --no-privileges --exit-on-error --single-transaction --dbname="$URL"'
case "$ARCHIVO" in
  *.enc)
    [ -s "${CLAVE_RESPALDO_ARCHIVO:-}" ] || fallar "la copia está cifrada: falta CLAVE_RESPALDO_ARCHIVO"
    openssl enc -d -aes-256-cbc -pbkdf2 -iter 600000 -pass "file:$(ruta "$CLAVE_RESPALDO_ARCHIVO")" -in "$ARCHIVO" |
      pg "$DESTINO_URL" "$ORDEN"
    ;;
  *) pg "$DESTINO_URL" "$ORDEN" <"$ARCHIVO" ;;
esac
echo "Restaurado. Falta comprobarlo: manage.py inventario_integridad --comparar <el inventario del origen>"
