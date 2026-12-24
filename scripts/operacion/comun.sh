# Lo que comparten los guiones de respaldo. Solo necesitan Docker y openssl: el cliente de PostgreSQL sale de la
# imagen oficial, de la misma versión que el servidor. La URL viaja por el entorno, nunca como argumento, para que la
# clave no aparezca en la lista de procesos.
set -euo pipefail
IMAGEN=postgres:17

fallar() { echo "ERROR: $*" >&2; exit 1; }

# pg <URL> <orden con "$URL">: corre un cliente de PostgreSQL. Desde el contenedor, localhost es otro equipo
pg() {
  local url="${1//@localhost/@host.docker.internal}"
  url="${url//@127.0.0.1/@host.docker.internal}"
  URL="$url" docker run --rm -i --add-host=host.docker.internal:host-gateway -e URL "$IMAGEN" sh -c "$2"
}

# La ruta como la entienden los programas de Windows; en Linux y macOS queda igual
ruta() { if command -v cygpath >/dev/null; then cygpath -m "$1"; else printf '%s' "$1"; fi; }

huella_archivo() { openssl dgst -sha256 -r "$1" | cut -d' ' -f1; }
