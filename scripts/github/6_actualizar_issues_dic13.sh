#!/usr/bin/env bash
# Actualiza los issues del roadmap V1 con las decisiones del 10, 11 y 13 dic 2026
# (ver docs/decisiones.md, D14 a D28) y crea los 10 issues que faltan.
#
# Uso (desde la raíz del repo):  ./scripts/github/6_actualizar_issues_dic13.sh
# Se puede correr más de una vez: los cuerpos se reescriben igual, los issues nuevos
# solo se crean si no existen y los comentarios no se repiten.
#
# Requisitos: gh con sesión iniciada y permiso "project" (gh auth refresh -s project).
set -euo pipefail
REPO="ILUX-SCM-Dev/ilux-scm"
OWNER="ILUX-SCM-Dev"
PROJECT=1
M_ALFA="v1.0-α Demo solicitudes"
M_BETA="v1.0-β Flujo completo"
M_PROD="v1.0 Producción"
M_FASE2="Fase 2 (post V1)"
E0=14; E1=18; E2=26; E3=38; E4=47; E5=52; E6=57
MARCA="Actualizado el 13 dic 2026"

# ---------- comprobaciones ----------
for m in "$M_ALFA" "$M_BETA" "$M_PROD" "$M_FASE2"; do
  gh api "repos/$REPO/milestones?state=all&per_page=100" --jq '.[].title' | grep -Fxq "$m" \
    || { echo "Falta el milestone: $m" >&2; exit 1; }
done
ETIQUETAS=$(gh label list -R "$REPO" --limit 100 --json name --jq '.[].name')
for l in "épica" "decisión pendiente" "tipo: funcionalidad" "tipo: infra" "tipo: seguridad" \
         "tipo: pruebas" "tipo: docs" "area: backend" "area: frontend"; do
  grep -Fxq "$l" <<<"$ETIQUETAS" || { echo "Falta la etiqueta: $l" >&2; exit 1; }
done
gh issue view 58 -R "$REPO" --json number >/dev/null || { echo "No encuentro el #58: corre antes 5_roadmap_v1.sh" >&2; exit 1; }

DOD='**Definición de terminado**
- [ ] Pruebas automáticas nuevas y CI en verde
- [ ] Permisos por perfil revisados en la capa de servicios, la API y la pantalla
- [ ] Cambios de datos registrados en la bitácora
- [ ] Sin conexión: funciona y sincroniza si está dentro del alcance de D11; si no, la pantalla avisa que requiere conexión
- [ ] Los cambios de estado publican su aviso en vivo (D22), si aplica
- [ ] Nada propio de ILUX escrito en el código: sale de la configuración (D20)
- [ ] Horas reales registradas en el Project
- [ ] Revisado por otro integrante'
PIE='Decisiones citadas: `docs/decisiones.md`.'

# ---------- funciones ----------
sustituir() {
  sed -e "s/@ARRANQUE@/#${N_ARRANQUE:-?}/g" -e "s/@ASGI@/#${N_ASGI:-?}/g" \
      -e "s/@SESION@/#${N_SESION:-?}/g"     -e "s/@CONFIG@/#${N_CONFIG:-?}/g" \
      -e "s/@CI@/#${N_CI:-?}/g"             -e "s/@PROYECTOS@/#${N_PROYECTOS:-?}/g" \
      -e "s/@AVISOS@/#${N_AVISOS:-?}/g"     -e "s/@CATALOGO@/#${N_CATALOGO:-?}/g" \
      -e "s/@CARGA@/#${N_CARGA:-?}/g"       -e "s/@ENTREGA@/#${N_ENTREGA:-?}/g"
}
armar_cuerpo() {  # $1 = "dod" o vacío; cuerpo por stdin
  local body
  body=$(sustituir)
  [ "${1:-}" = "dod" ] && body="$body"$'\n\n'"$DOD"
  printf '%s\n\n%s' "$body" "$PIE"
}
id_de() { gh api "repos/$REPO/issues/$1" --jq .id; }
colgar() {  # colgar HIJO PADRE
  gh api -X POST "repos/$REPO/issues/$2/sub_issues" -F sub_issue_id="$(id_de "$1")" --silent \
    || echo "  ! no pude colgar #$1 de #$2 (¿ya estaba?)" >&2
}
numero_por_titulo() {
  gh issue list -R "$REPO" --state all --limit 300 --json number,title \
    --jq '.[] | "\(.number)\t\(.title)"' | awk -F'\t' -v t="$1" '$2==t && !f {print $1; f=1}'
}
# crear TITULO ETIQUETAS MILESTONE PADRE [dod]  (cuerpo por stdin) -> imprime el número
crear() {
  local body num url
  body=$(armar_cuerpo "${5:-}")
  num=$(numero_por_titulo "$1")
  if [ -n "$num" ]; then
    echo "  = #$num ya existía: $1" >&2
  else
    url=$(gh issue create -R "$REPO" --title "$1" --label "$2" --milestone "$3" --body "$body")
    num=${url##*/}
    gh project item-add "$PROJECT" --owner "$OWNER" --url "$url" >/dev/null 2>&1 || true
    colgar "$num" "$4"
    echo "  + #$num $1" >&2
  fi
  echo "$num"
}
# editar NUMERO TITULO [dod]  (cuerpo por stdin)
editar() {
  local body
  body=$(armar_cuerpo "${3:-}")
  gh issue edit "$1" -R "$REPO" --title "$2" --body "$body" >/dev/null
  echo "  ~ #$1 $2" >&2
}
nota_una_vez() {  # nota_una_vez NUMERO TEXTO
  if ! gh issue view "$1" -R "$REPO" --json comments --jq '.comments[].body' | grep -Fq "$MARCA"; then
    gh issue comment "$1" -R "$REPO" --body "**$MARCA.** $2" >/dev/null
  fi
}
poner_etiqueta() { gh issue edit "$1" -R "$REPO" --add-label "$2" >/dev/null; }
quitar_etiqueta() { gh issue edit "$1" -R "$REPO" --remove-label "$2" >/dev/null 2>&1 || true; }
ordenar() {  # ordenar PADRE HIJO1 HIJO2 ...  (deja los hijos en ese orden)
  local padre=$1; shift
  local prev=$1; shift
  for h in "$@"; do
    gh api -X PATCH "repos/$REPO/issues/$padre/sub_issues/priority" \
      -F sub_issue_id="$(id_de "$h")" -F after_id="$(id_de "$prev")" --silent \
      || echo "  ! no pude ordenar #$h en #$padre" >&2
    prev=$h
  done
}
milestone_desc() {  # milestone_desc TITULO DESCRIPCION
  local n
  n=$(gh api "repos/$REPO/milestones?state=all&per_page=100" --jq ".[] | select(.title==\"$1\") | .number")
  gh api -X PATCH "repos/$REPO/milestones/$n" -f description="$2" --silent
  echo "  ~ milestone $1" >&2
}

# =====================================================================================
echo "1/4 Issues nuevos" >&2

N_ARRANQUE=$(crear "Arranque tras la aprobación: contrato, información inicial, accesos y pendientes" \
  "tipo: docs,decisión pendiente" "$M_ALFA" "$E0" <<'EOF'
El plazo de la propuesta (40 días calendario, D28) empieza cuando están la firma, el anticipo, la información inicial y los accesos. Este issue reúne todo eso. El detalle de cada pendiente está en `docs/decisiones.md`.

**Contrato**
- [ ] Contrato corto firmado: alcance, pagos, licencia y datos personales (T4)
- [ ] Anticipo recibido
- [ ] Definido quién factura (T3)

**Información inicial de ILUX**
- [ ] Base definitiva de materiales, herramientas y equipos con sus unidades (#5)
- [ ] Lista de empleados con su perfil (una cuenta por persona)
- [ ] Proyectos y clientes activos (D21)
- [ ] Logo en buena resolución y datos del formato OP-I-F-01 (D10)
- [ ] Número de remisión vigente el día del lanzamiento (D9)
- [ ] Grupo piloto de técnicos
- [ ] Persona de contacto de Tecnología

**Accesos**
- [ ] Cuenta de DigitalOcean a nombre de ILUX, con el equipo como miembro (P11)
- [ ] Subdominio (por ejemplo `scm.ilux.com.co`) y acceso al DNS (P12)

**Pendientes con ILUX**
- [ ] P1 ¿Aceptan el alcance sin conexión operativo (D11)?
- [ ] P2 ¿Quién puede recibir una remisión al escanear? ¿Qué pasa si dos escanean la misma?
- [ ] P3 Remisión manual: ¿solo sobre solicitudes autorizadas? ¿Puede llevar elementos que no estaban en la solicitud?
- [ ] P4 ¿Hay estado por siniestro o no entrega? ¿Quién lo marca?
- [ ] P5 Conductor: ¿solo el nombre o también placa o medio de transporte?
- [ ] P6 Catálogo: ¿alguien más crea elementos? ¿Requiere aprobación?
- [ ] P7 ¿Se registra la cantidad real recibida en "Recibido con novedad"?
- [ ] P8 ¿Cuántas solicitudes y remisiones hay al mes?
- [ ] P9 ¿Solo la líder y el administrador crean proyectos? ¿El cliente también va en lista?
- [ ] P10 ¿El número de servicio es del proyecto o de cada solicitud?

**Equipo**
- [ ] T1 Repositorio privado antes de producción y plan de GitHub
- [ ] T2 Nombre del producto
- [ ] Fijar las fechas de los milestones con los 40 días (propuesta: α el día 15, β el día 30, Producción el día 40)
- [ ] Anotar las respuestas en `docs/decisiones.md`
EOF
)

N_ASGI=$(crear "[D23] Pasar de waitress a ASGI con Django Channels y empaquetar con Docker" \
  "tipo: infra,area: backend" "$M_ALFA" "$E1" <<'EOF'
**Decisiones D22, D23 y D24:** el tiempo real necesita WebSockets y waitress (WSGI) no los maneja. Ver `docs/adr/0001` y `0003`.

- [ ] Servidor ASGI (Uvicorn o Daphne) que sirve API, WebSockets, estáticos y la PWA
- [ ] Django Channels con Valkey como capa entre procesos
- [ ] Conexión `wss://` que solo acepta sesión válida y el origen propio; prueba de humo con un evento
- [ ] Reorganizar en los módulos de D23 (apps de Django) sin romper lo existente
- [ ] Dockerfile y especificación de la app (infraestructura como código, D20)
- [ ] El CI construye la imagen
EOF
)

N_SESION=$(crear "[D26] Sesión segura: cookie, doble factor para perfiles con privilegios y check --deploy" \
  "tipo: seguridad,area: backend,area: frontend" "$M_ALFA" "$E1" dod <<'EOF'
**Decisión D26:** la sesión y las cuentas se endurecen antes de construir encima.

- [ ] Sesión con cookie HttpOnly, Secure y SameSite en lugar del token guardado en el navegador
- [ ] CSRF activo para la API
- [ ] Contraseñas con Argon2; se mantiene el bloqueo por intentos fallidos
- [ ] Doble factor (TOTP) para administrador, líder de servicios y director operativo
- [ ] Cierre de sesión por inactividad, con tiempo configurable (D20)
- [ ] Límite de peticiones en el inicio de sesión y en la API
- [ ] HSTS y CSP; `manage.py check --deploy` sin advertencias con la configuración de producción
EOF
)

N_CONFIG=$(crear "[D19, D20] Configuración de la empresa: formato, logo, consecutivos y opciones del flujo" \
  "tipo: funcionalidad,area: backend,area: frontend" "$M_ALFA" "$E1" dod <<'EOF'
**Decisiones D19 y D20:** la empresa cambia estos datos sin llamar al equipo, y el mismo código sirve a otra empresa.

- [ ] Nombre de la empresa, logo y colores
- [ ] Datos del formato: código (OP-I-F-01), versión, vigencia, dirección, teléfono y correo (D10)
- [ ] Prefijos y número inicial de los consecutivos, solo hacia adelante (D7, D9)
- [ ] Opciones del flujo: aprobación del cliente con la casilla Cotización, remisión manual, tiempo de sesión
- [ ] Solo el administrador la edita; cada cambio queda en la bitácora
- [ ] Buscar y quitar todo lo de ILUX escrito en el código (textos, logo, datos del PDF)
EOF
)

N_CI=$(crear "CI completo: formato, auditoría de dependencias y Dependabot" \
  "tipo: infra,tipo: seguridad" "$M_ALFA" "$E1" <<'EOF'
**Decisión D26 y reglas de calidad (13 dic):** ningún cambio llega a producción sin PR revisado y CI en verde.

- [ ] ruff y black en Python; eslint y prettier en React
- [ ] pip-audit y npm audit sin vulnerabilidades altas
- [ ] `manage.py check --deploy` con la configuración de producción (@SESION@)
- [ ] Dependabot para Python, npm y GitHub Actions
- [ ] Revisión de PR obligatoria (regla de rama; ver T1 si el repo pasa a privado)
- [ ] Meta propuesta: 80 % de cobertura en la capa de servicios
EOF
)

N_PROYECTOS=$(crear "[D21] Proyectos y clientes: panel de la líder y lista con búsqueda" \
  "tipo: funcionalidad,area: backend,area: frontend,decisión pendiente" "$M_ALFA" "$E2" dod <<'EOF'
**Decisión D21 (11 dic, reemplaza D4):** el proyecto deja de escribirse a mano para evitar errores de digitación.

- [ ] Modelo Proyecto: nombre, número del proyecto o servicio, cliente, estado (activo o archivado), quién lo creó y cuándo
- [ ] Modelo Cliente (propuesta, P9): al elegir el proyecto, el cliente se llena solo
- [ ] Panel dentro de la app: solo la líder de servicios y el administrador crean, editan o archivan
- [ ] Un proyecto con historial no se borra: se archiva y deja de salir en la lista
- [ ] API de búsqueda por nombre o número; copia local de los activos para trabajar sin señal
- [ ] Carga inicial con los proyectos y clientes que entregue ILUX (@ARRANQUE@)
- [ ] Aviso en vivo cuando cambia la lista

**Pendiente con ILUX:** P9 (quién crea proyectos y si el cliente va en lista) y P10 (número de servicio).
EOF
)

N_AVISOS=$(crear "[D22] Avisos en vivo: notificaciones guardadas y eventos de solicitudes" \
  "tipo: funcionalidad,area: backend,area: frontend" "$M_ALFA" "$E2" dod <<'EOF'
**Decisión D22:** la API REST es la fuente de verdad y el WebSocket solo avisa. Depende de @ASGI@. Ver `docs/adr/0003`.

- [ ] Modelo Notificación (destinatario, tipo, identificador, leída), para que quien estaba sin señal la vea al volver
- [ ] Grupos por usuario, por perfil y por pantalla abierta
- [ ] La capa de servicios guarda y después publica el evento por Valkey; el navegador pide el detalle a la API
- [ ] Por el canal solo viajan el tipo de evento y un identificador, nada sensible
- [ ] Reconexión automática con esperas crecientes y recuperación de los avisos perdidos
- [ ] Al cerrar sesión o desactivar un usuario se cierran sus conexiones
- [ ] Eventos de solicitudes: enviada (líder y Diana), devuelta (solicitante), autorizada (almacén); cambios de catálogo o proyectos (todos)

Los eventos de remisiones y recepción se agregan en cada issue de las Fases 3 y 4.
EOF
)

N_CATALOGO=$(crear "[D17, D19] Panel de catálogo con importador y exportación completa de datos" \
  "tipo: funcionalidad,area: backend,area: frontend" "$M_PROD" "$E5" dod <<'EOF'
**Decisiones D17 y D19:** la empresa mantiene su catálogo y saca su información sin llamar al equipo.

- [ ] Panel de catálogo dentro de la app: crear, editar y archivar materiales, herramientas y equipos con su unidad (líder y administrador)
- [ ] Importar el Excel del catálogo desde el panel, con vista previa y reporte de errores
- [ ] Un elemento con historial se archiva, no se borra
- [ ] Exportación completa de los datos en Excel o CSV (administrador)
- [ ] Aviso en vivo para refrescar las listas

**Pendiente con ILUX:** P6. El panel de usuarios está en #20.
EOF
)

N_CARGA=$(crear "[D18] Prueba de carga con 50 usuarios y escaneo OWASP ZAP" \
  "tipo: pruebas,tipo: seguridad" "$M_PROD" "$E6" <<'EOF'
**Decisiones D18 y D26:** de 30 a 50 usuarios a la vez es carga baja, pero el pico real llega de golpe al final de la jornada, cuando los operarios recuperan la señal.

Con Locust, contra el entorno de pruebas:
- [ ] 50 usuarios virtuales durante 15 minutos: iniciar sesión, buscar en el catálogo, crear y autorizar solicitudes, generar remisiones, escanear y firmar
- [ ] Ráfaga de sincronización: 20 dispositivos envían su cola al mismo tiempo
- [ ] 50 conexiones WebSocket abiertas y estables durante toda la prueba

Metas propuestas:
- [ ] 95 % de las respuestas de la API en menos de 500 ms
- [ ] Un PDF en menos de 3 segundos
- [ ] Cero errores
- [ ] CPU por debajo de 70 % y memoria por debajo de 80 %

Si no se cumplen: primero la app de 2 GiB (con aprobación de ILUX, D24); si aún falta, PDF y Excel en un proceso aparte.

- [ ] Escaneo base con OWASP ZAP sin hallazgos altos
- [ ] Resultados documentados para el acta de entrega
EOF
)

N_ENTREGA=$(crear "Entrega a ILUX: acta, código fuente, documentación y traspaso de accesos" \
  "tipo: docs" "$M_PROD" "$E6" <<'EOF'
**Decisiones D27 y D28:** la entrega se hace con acta firmada, sin aceptación automática, y debe permitir que ILUX cambie de proveedor de mantenimiento.

- [ ] Acta de entrega: alcance V1, pruebas de aceptación (#4), producción, configuración, capacitación, código fuente y documentación
- [ ] Copia del código fuente y documentación técnica (`docs/adr/`, manuales de #12)
- [ ] Todas las cuentas (DigitalOcean, monitoreo, dominio) a nombre de ILUX; el equipo solo como miembro
- [ ] Carga inicial hecha: catálogo, usuarios, proyectos y clientes
- [ ] Resultados de la prueba de carga y de seguridad (@CARGA@)
- [ ] El soporte y la garantía empiezan cuando ILUX firma el acta
EOF
)
# el #CARGA se creó antes que #ENTREGA: se corrige su referencia
editar "$N_CARGA" "[D18] Prueba de carga con 50 usuarios y escaneo OWASP ZAP" <<'EOF'
**Decisiones D18 y D26:** de 30 a 50 usuarios a la vez es carga baja, pero el pico real llega de golpe al final de la jornada, cuando los operarios recuperan la señal.

Con Locust, contra el entorno de pruebas:
- [ ] 50 usuarios virtuales durante 15 minutos: iniciar sesión, buscar en el catálogo, crear y autorizar solicitudes, generar remisiones, escanear y firmar
- [ ] Ráfaga de sincronización: 20 dispositivos envían su cola al mismo tiempo
- [ ] 50 conexiones WebSocket abiertas y estables durante toda la prueba

Metas propuestas:
- [ ] 95 % de las respuestas de la API en menos de 500 ms
- [ ] Un PDF en menos de 3 segundos
- [ ] Cero errores
- [ ] CPU por debajo de 70 % y memoria por debajo de 80 %

Si no se cumplen: primero la app de 2 GiB (con aprobación de ILUX, D24); si aún falta, PDF y Excel en un proceso aparte.

- [ ] Escaneo base con OWASP ZAP sin hallazgos altos
- [ ] Resultados documentados para el acta (@ENTREGA@)
EOF

# =====================================================================================
echo "2/4 Issues existentes" >&2

# ---------- Épica 0 ----------
editar 14 "Épica 0 · Alineación: decisiones, modelo y organización" <<'EOF'
Fase 0 del roadmap V1. Va primero porque el modelo de datos depende de las decisiones con ILUX.

**Listo cuando**
- [ ] Requerimientos, decisiones D1–D28 y ADR en `docs/` (#15, PR #59)
- [ ] Arranque con ILUX completo: contrato, información inicial, accesos y pendientes respondidos (@ARRANQUE@)
- [ ] Modelo de datos, estados, permisos, eventos en vivo y alcance sin conexión diseñados y revisados por los tres (#17)
- [ ] Los PR cierran issues solos (`Closes #N`)
- [ ] `main` de antes del cambio etiquetado como `v0.1-prototipo` (lo que ya vio Diana)
- [ ] Fechas de los milestones fijadas con el plazo de 40 días (D28)

Fuentes: documento maestro de requerimientos de ILUX (v1.0, nov 2026), reuniones del 1 y 10 dic, reunión con el experto del 11 dic y propuesta del 13 dic.
EOF

editar 15 "Pasar requerimientos y decisiones a docs/" <<'EOF'
- [ ] `docs/requerimientos-v1.md`: resumen del documento de ILUX con las notas a mano y los cambios del 10, 11 y 13 dic
- [ ] `docs/decisiones.md`: D1–D28 con estado y fecha, pendientes P1–P12 y T1–T4, propuestas para el diseño
- [ ] `docs/adr/`: monolito modular, PostgreSQL gestionado, tiempo real, una instalación por cliente, DigitalOcean y sin conexión operativo
- [ ] `docs/flujo-de-trabajo.md`: épicas, sub-issues, definición de terminado y horas reales
- [ ] Nada comercial (precios, pagos) en el repo mientras sea público

Lo cubre el PR #59.
EOF

editar 17 "Diseño del modelo de datos, estados, permisos, tiempo real y sin conexión" <<'EOF'
Diseño en papel antes de programar la Fase 1. Se revisa entre los tres y se guarda en `docs/`. Parte de las propuestas de `docs/decisiones.md`.

- [ ] Diagrama entidad-relación por módulo (D23): usuarios y perfiles, configuración de la empresa, catálogo, proyectos y clientes, solicitud (elementos, actividades, firmas), remisión (versiones, elementos E/R/P/D, conductor en texto), recepción (por elemento, novedad, cantidad recibida, firma), notificaciones, bitácora, cola de sincronización
- [ ] Estados de la solicitud (§10.1 + Cancelada) con D2: firma de la líder o de Diana siempre; aprobación del cliente solo con la casilla Cotización
- [ ] Estados de la remisión (propuesta): En preparación → Despachada → Recibida / Recibida con novedades, más Anulada (D7) y excepción por siniestro (P4)
- [ ] Matriz de permisos perfil × acción: Operativo/Ingeniería, Almacén, Líder de servicios, Director operativo y Administrador (D3, D16, D17, D19, D21)
- [ ] Contrato de la API REST y de los eventos en vivo: qué evento, a qué grupo y con qué identificador (D22)
- [ ] Alcance sin conexión (D11): qué se guarda en el celular, qué remisiones se descargan para recibir sin señal, cola de acciones, números provisionales y conflictos (por ejemplo, dos personas escanean la misma remisión, P2)
- [ ] Dónde vive cada dato (D25): PostgreSQL, PDF oficiales versionados, IndexedDB
- [ ] Revisado por los tres antes de empezar la Fase 1
EOF

editar 1 "Actualizar README con la estructura backend/ frontend/ docs/" <<'EOF'
El repo se reorganizó: Django quedó en `backend/`. El README todavía explica la estructura vieja.

- [ ] Cómo levantar el proyecto (hoy: `cd backend && ./iniciar.sh`; después de @ASGI@ y #23: Docker Compose)
- [ ] Dónde poner `data/BASE_DE_DATOS_MATERIAL.xls` (no se sube al repo)
- [ ] Cómo compilar el front (`frontend/` → `npm run build`)
- [ ] Enlaces a `docs/requerimientos-v1.md`, `docs/decisiones.md` y `docs/adr/`
EOF

# ---------- Épica 1 ----------
editar 18 "Épica 1 · Fundaciones: arquitectura, seguridad, perfiles, configuración y sin conexión" <<'EOF'
Fase 1 (etapa 1 del §15). Todo lo demás usa estas piezas: ASGI con tiempo real (D22, D23), base de datos y entornos (D24), sesión segura y CI (D26), perfiles y usuarios, bitácora, consecutivos, configuración de la empresa (D19, D20) y la base sin conexión (D11).

Orden sugerido: el de la lista de sub-issues.

**Listo cuando** todos los sub-issues están cerrados y la app corre en Docker Compose igual que en producción, con los perfiles nuevos.
EOF

editar 19 "[§5] Perfiles y permisos con grupos de Django" dod <<'EOF'
**Requisito (§5) con D1, D3, D16, D17, D19 y D21:** cada trabajador tiene usuario y contraseña propios y permisos según su perfil.

Perfiles: Operativo / Ingeniería (uno solo), Almacén, Líder de servicios, Director operativo (Diana) y Administrador. El conductor no tiene usuario (D15).

- [ ] Grupos y permisos creados por migración, no a mano
- [ ] Reemplazar la regla actual `is_staff` (admin/operador) en todas las vistas
- [ ] Permisos revisados en la capa de servicios, no solo en la API o en la pantalla (D23)
- [ ] Líder y administrador: usuarios, proyectos y catálogo. Administrador: configuración de la empresa. Administrador y Diana: bitácora
- [ ] No existe el permiso de reasignar remisiones (D16)
- [ ] El menú y las pantallas muestran solo lo que el perfil puede hacer
- [ ] Pruebas automáticas de permisos para cada perfil, en el CI
EOF

editar 20 "[§5, §14] Usuarios: panel de la líder, restablecer contraseña y migrar Empleado" dod <<'EOF'
**Requisito (§5) con D15, D19 y D26:** la líder de servicios y el administrador crean, editan, activan y desactivan usuarios, les asignan perfil y les restablecen la contraseña, sin llamar al equipo.

- [ ] Panel de usuarios dentro de la app (no el `/admin` de Django): crear, editar, activar o desactivar, asignar perfil
- [ ] Restablecer contraseña desde el panel (la V1 no envía correos)
- [ ] Migración: los `Empleado` actuales pasan a usuarios, o se descartan si son de demo
- [ ] Un usuario desactivado no puede entrar, sus conexiones en vivo se cierran y su historial se conserva
- [ ] Carga inicial desde la lista de empleados de ILUX (@ARRANQUE@)
- [ ] Revisar si la cédula hace falta (Ley 1581: guardar solo lo necesario)

Quitado el 13 dic: la "lista corta de conductores". El conductor se escribe en la remisión (D15, #43).
EOF

editar 21 "[§12] Bitácora de auditoría" dod <<'EOF'
**Requisito (§12) con D26:** registrar quién creó, modificó (valor anterior y nuevo), aprobó, firmó, generó, despachó y recibió. Nadie la puede borrar desde la app.

Se construye en la Fase 1 para que cada feature registre desde el primer día.

- [ ] Modelo de evento: usuario, fecha y hora, acción, objeto, valor anterior, valor nuevo, IP o dispositivo
- [ ] Una sola función de la capa de servicios para registrar eventos, usada por todas las features
- [ ] Solo se agrega: el usuario de base de datos de la app no puede modificar ni borrar esa tabla
- [ ] Inicios de sesión, intentos fallidos y bloqueos también quedan registrados
- [ ] Los eventos hechos sin conexión guardan la hora real del celular y la hora de sincronización

La consulta con filtros para el administrador y Diana está en #54.
EOF

editar 22 "[§6.5, §7.3] Consecutivos de solicitud y de remisión" dod <<'EOF'
**Requisito (§6.5, §7.3, §17) con D7, D9 y D20:** números automáticos, únicos y sin duplicados aunque varios usuarios generen al mismo tiempo.

- [ ] Serie de solicitudes con prefijo configurable (por defecto `SOL-AAAA-NNNN`)
- [ ] Serie de remisiones de cuatro dígitos; el número inicial se fija en la configuración de la empresa (@CONFIG@)
- [ ] Solo el administrador corrige el número inicial, solo hacia adelante, y queda en la bitácora
- [ ] Un número usado nunca se reutiliza (tampoco si la solicitud se cancela o la remisión se anula)
- [ ] Los números se asignan solo en el servidor: lo creado sin señal es "Provisional" hasta sincronizar (D11)
- [ ] Prueba automática de concurrencia en PostgreSQL (#23)
EOF

editar 23 "PostgreSQL y Valkey con Docker Compose, configuración por entorno y CI" <<'EOF'
**Decisiones D18, D24 y D25:** SQLite ignora `select_for_update`, que protege el consecutivo, y no aguanta escrituras simultáneas de 30 o más usuarios. Local debe parecerse a producción. Ver `docs/adr/0002`.

- [ ] Docker Compose con PostgreSQL y Valkey para desarrollo
- [ ] Configuración separada por entorno (base, desarrollo, producción); todo lo sensible en variables de entorno (`DATABASE_URL`, Valkey, clave secreta)
- [ ] El CI usa servicios de PostgreSQL y Valkey
- [ ] Las pruebas actuales pasan en PostgreSQL
- [ ] README: cómo levantarlo en Fedora (#1)

Va junto con @ASGI@.
EOF

editar 24 "Componentes de formulario reutilizables" dod <<'EOF'
**Requisito (§6.1, §6.3, §14) con D15 y D21:** campos con formato automático, iguales en todas las pantallas.

- [ ] Número entero con separador de miles, sin decimales (opción en rojo y negrita, para el número de servicio)
- [ ] Número con decimales (por ejemplo 1,5 horas)
- [ ] Sí / No
- [ ] Fecha sin hora
- [ ] Lista desplegable con búsqueda que no admite valores nuevos (proyecto y cliente, D21); filtra desde 2–3 letras, también sobre la copia local sin señal
- [ ] Texto libre con sugerencias de valores ya usados (conductor, D15)
- [ ] Se manejan con teclado y lector de pantalla, y son cómodos en celular
EOF

editar 25 "[D11] Sin conexión operativo: cola local y sincronización" dod <<'EOF'
**Decisión D11 (modificada el 13 dic; falta la aceptación de ILUX, P1):** el modo sin conexión cubre el trabajo del operativo o ingeniero en la obra y lo demás requiere conexión. El corte real es corto: casi todos recuperan Wi-Fi el mismo día (10 dic). Ver `docs/adr/0006`.

**Sin señal se puede:** consultar el catálogo, los proyectos y las remisiones descargados; crear y editar solicitudes en cola; escanear el QR de remisiones guardadas en el celular; confirmar elementos; registrar novedades y cantidades recibidas; firmar; y sincronizar al volver la señal.

**Requiere conexión:** autorizaciones, administración, despacho, remisión oficial, consecutivos, documentos definitivos y avisos en tiempo real.

- [ ] Cada registro nace en el celular con un identificador propio (UUID); parte de lo que ya hace la app con las remisiones firmadas
- [ ] Cola local (IndexedDB) que se envía en orden al volver la señal, con reintentos sin duplicar
- [ ] Lo creado sin señal se ve "Provisional" y recibe su número oficial y su PDF al sincronizar
- [ ] El servidor valida cada acción; si una ya no es válida (por ejemplo, otro ya recibió esa remisión), se rechaza y se avisa a quien la hizo
- [ ] Definir qué remisiones se descargan para poder recibir sin señal (depende de P2)
- [ ] La copia local se borra al cerrar sesión; trabajar sin señal exige haber iniciado sesión con señal en las últimas horas
- [ ] Las pantallas fuera del alcance avisan "requiere conexión"
- [ ] Indicador visible: en línea, sin conexión, pendientes por enviar
- [ ] Aguanta la ráfaga del final de la jornada (se mide en @CARGA@)
EOF
poner_etiqueta 25 "decisión pendiente"
nota_una_vez 25 "Alcance reducido a \"sin conexión operativo\" (D11 modificada). Antes cubría todas las funciones; ahora autorizaciones, despacho, consecutivos y documentos definitivos requieren conexión. Falta la aceptación de ILUX (P1)."

# ---------- Épica 2 ----------
editar 26 "Épica 2 · Módulo 1: Solicitudes y panel de la líder" <<'EOF'
Fase 2 (etapas 2 y 3 del §15): el operativo diligencia la solicitud desde la obra, con el proyecto de una lista (D21), y la líder de servicios la revisa y la firma (D2). Los avisos llegan en vivo (D22).

**Cierra con:** Demo 1 a ILUX — la líder y un operativo prueban el formulario real.
EOF

editar 27 "[§6, §10.1] Modelo y API de solicitud con estados" dod <<'EOF'
**Requisito (§6, §10.1) con D2, D7, D8 y D21:** solicitud con elementos y actividades, y sus estados automáticos.

Estados: En elaboración (borrador, sin límite de tiempo) → En revisión → Devuelta para corrección → Pendiente de aprobación del cliente (solo con la casilla Cotización) → Pendiente de autorización → Autorizada para almacén → En proceso de despacho → Remisionada completamente; más Cancelada (con motivo).

- [ ] Modelos: solicitud (proyecto y cliente de las listas de @PROYECTOS@), elementos (material, unidad, cantidad) y actividades enumeradas
- [ ] Transiciones solo en la capa de servicios, con quién puede hacer cada una
- [ ] D2: siempre necesita la firma de la líder o de Diana para pasar a almacén; con la casilla Cotización, además, la aprobación del cliente
- [ ] La solicitud original nunca se sobrescribe (§7.2)
- [ ] Ningún valor en pesos
- [ ] Creada sin señal: entra en la cola y recibe su número al sincronizar (D11)
- [ ] Cada cambio de estado publica su evento en vivo (@AVISOS@)

**Pendiente con ILUX:** P10, si el número de servicio va en el proyecto o en la solicitud.
EOF
poner_etiqueta 27 "decisión pendiente"

editar 28 "[§6.1] Formulario: información general del servicio" dod <<'EOF'
**Requisito (§6.1 + notas a mano) con D21:**

- [ ] Fecha y hora de la solicitud automáticas, en un mismo renglón
- [ ] Fecha requerida (sin hora)
- [ ] Proyecto: lista desplegable con búsqueda (@PROYECTOS@); no se escriben valores nuevos. Si no aparece, la pantalla indica que la líder debe crearlo
- [ ] Cliente: se llena solo al elegir el proyecto (propuesta, P9)
- [ ] Solicitante automático
- [ ] Número de servicio: entero, separador de miles, en rojo y negrita (P10: ¿viene del proyecto?)
- [ ] Número de cotización interna: entero, separador de miles
- [ ] Tipo de solicitud: 4 casillas independientes (Material, Herramientas, Equipo de seguridad, Cotización)
- [ ] Actividades: varias, enumeradas automáticamente
- [ ] Observaciones: texto amplio que conserva todo
- [ ] SIN campo "valor de cotización"
- [ ] Sin señal: usa la copia local de proyectos activos
EOF
poner_etiqueta 28 "decisión pendiente"
nota_una_vez 28 "El proyecto ya no es texto libre: sale de una lista con búsqueda que crean la líder o el administrador (D21, reemplaza D4)."

editar 29 "[§6.2] Buscador dinámico de materiales" dod <<'EOF'
**Requisito (§6.2) con D17:** buscar por nombre o parte del nombre sobre el catálogo, con coincidencias mientras se escribe.

- [ ] Coincidencias desde pocas letras, sin que estorben tildes ni mayúsculas
- [ ] Al elegir, muestra la unidad registrada; el usuario escribe la cantidad y pulsa Agregar
- [ ] Lista: Código · Elemento · Unidad · Cantidad · Editar / Eliminar
- [ ] Decimales solo en unidades que lo admiten
- [ ] Funciona sin conexión con el catálogo guardado en el celular
- [ ] La lista se refresca sola cuando cambia el catálogo (aviso en vivo)
- [ ] Si un elemento no existe, lo crea la líder o el administrador desde el panel de catálogo (@CATALOGO@)
EOF

editar 30 "[§6.3] Formulario: información operativa del servicio" dod <<'EOF'
**Requisito (§6.3 + notas a mano):**

- [ ] Número de técnicos, de auxiliares y de días: enteros
- [ ] Cantidad de horas: con decimales (por ejemplo 1,5)
- [ ] Horario: Diurno / Nocturno
- [ ] ¿Requiere vehículo de la empresa? Sí / No
- [ ] ¿Se requieren viáticos? Sí / No
- [ ] SIN campo "valor de viáticos" (tachado en la reunión)
EOF

editar 31 "[§6.5] Guardar borrador y enviar a la líder de servicios" dod <<'EOF'
**Requisito (§6.5) con D8, D11 y D22:**

- [ ] Guardar como borrador (En elaboración) y retomarlo después, sin límite de tiempo
- [ ] Enviar: asigna el número SOL, registra fecha, hora y solicitante, y pasa a "En revisión"
- [ ] Aviso en vivo a la líder y a Diana (@AVISOS@)
- [ ] Sin señal: queda "Provisional" en la cola y se envía al sincronizar
EOF

editar 32 "Mis solicitudes (operativo)" dod <<'EOF'
**Requisito (§5):** el operativo consulta sus solicitudes y su estado, y corrige las devueltas.

- [ ] Lista de mis solicitudes con su estado, actualizada en vivo
- [ ] Búsqueda por número
- [ ] Abrir una devuelta, ver el motivo, corregirla y reenviarla (también sin señal, en cola)
- [ ] Sin señal: ver las mías que estén descargadas
EOF

editar 33 "[§6.6] Panel de la líder: lista, filtro por estado y búsqueda por número" dod <<'EOF'
**Requisito (§6.6 + notas a mano):** cada registro muestra número y fecha de creación, proyecto y cliente, solicitante y número de servicio, y estado.

- [ ] Filtro por estado
- [ ] Las listas no muestran todo: una solicitud se encuentra buscando su número
- [ ] Se distinguen las que llevan Cotización (aprobación del cliente) de las que no (D2)
- [ ] Las nuevas llegan en vivo, sin recargar (D22)
- [ ] Visible para la líder, Diana (director operativo) y el administrador
- [ ] Requiere conexión (D11)
EOF

editar 34 "[§6.6] Revisar solicitud: modificar y devolver para corrección" dod <<'EOF'
**Requisito (§6.6, §12):**

- [ ] La líder modifica materiales, cantidades y demás información
- [ ] Cada cambio queda en la bitácora con valor anterior y nuevo
- [ ] Devolver al solicitante con motivo → "Devuelta para corrección" y aviso en vivo al solicitante
- [ ] Requiere conexión (D11)
EOF

editar 35 "[§6.4] Aprobación del cliente y firmas de autorización" dod <<'EOF'
**Requisito (§6.4, §6.6 + nota a mano) con D2, cerrada el 10 dic:**

- [ ] Solo con la casilla Cotización: la líder marca a mano "cotización aprobada por el cliente" (sin adjuntar soportes)
- [ ] Firma en pantalla de la líder o de Diana (director operativo); con la de la líder basta
- [ ] Las firmas solo aparecen en la vista de la líder y de Diana, no en el formulario del operativo
- [ ] Regla: siempre una firma; con Cotización, además, la aprobación del cliente → "Autorizada para almacén" automáticamente
- [ ] La firma queda ligada al usuario de la sesión (§17)
- [ ] Aviso en vivo a almacén al autorizar
- [ ] Requiere conexión (D11)
EOF

editar 36 "[D7] Cancelar una solicitud con motivo" dod <<'EOF'
**Decisión D7:** si el cliente cancela el servicio, la líder marca la solicitud "Cancelada" con un motivo.

- [ ] Motivo obligatorio
- [ ] Sigue visible en el historial; el número SOL no se reutiliza
- [ ] No se puede cancelar si ya tiene remisiones generadas (o definir qué pasa con ellas en #17)
- [ ] Requiere conexión (D11)
EOF

editar 37 "[§11] PDF y Excel de la solicitud" dod <<'EOF'
**Requisito (§11.1, §11.2) con D19 y D25:** documento organizado y profesional con la identificación de la empresa, código, versión y vigencia, consecutivo, información del servicio, responsables, materiales, cantidades, observaciones y firmas.

- [ ] PDF con los datos de la configuración de la empresa (@CONFIG@); pedir a SIG el código y la versión del formato de solicitud
- [ ] Excel individual
- [ ] Sale con el número oficial, después de sincronizar
- [ ] Se genera cuando se pide; no se guarda (D25)
EOF

# ---------- Épica 3 ----------
editar 38 "Épica 3 · Módulo 2: Almacén y remisiones" <<'EOF'
Fase 3 (etapas 4 y 5 del §15): almacén recibe las solicitudes autorizadas, prepara el despacho, genera las remisiones (también manuales, D14) y las despacha con el nombre del conductor (D15). La remisión no se asigna a nadie: recibe quien escanea el QR (D16).
EOF

editar 39 "[§7.1] Bandeja de almacén con solicitudes autorizadas" dod <<'EOF'
**Requisito (§7.1):** número y fecha, proyecto o servicio y cliente, solicitante y fecha requerida, materiales y unidades, observaciones y actividades, firmas de autorización.

- [ ] Solo solicitudes "Autorizada para almacén" o "En proceso de despacho"
- [ ] Búsqueda por número
- [ ] Las autorizadas llegan en vivo, sin recargar (D22)
- [ ] Requiere conexión (D11)
EOF

editar 40 "[§7.2] Preparar el despacho sin tocar la solicitud original" dod <<'EOF'
**Requisito (§7.2) con D5:** almacén cambia cantidades, materiales y unidades, elimina y agrega elementos, sin justificar cada cambio; puede editar hasta el final.

- [ ] Copia de trabajo editable; la solicitud original queda intacta como evidencia
- [ ] Escáner de código de barras opcional para agregar (reutiliza el actual)
- [ ] La solicitud pasa a "En proceso de despacho"
- [ ] Requiere conexión (D11)
EOF

editar 41 "[§7.3, D14] Generar remisión, también manual y en otro día" dod <<'EOF'
**Requisito (§7.3) con D9, D14 y D21:** la remisión toma de la solicitud el proyecto, el cliente, el número de servicio y el solicitante; los elementos son los que preparó almacén.

- [ ] Siempre ligada a una solicitud; hereda proyecto y cliente (en la remisión no se elige ni se escribe nada de eso)
- [ ] Remisión manual: almacén puede generarla otro día sin crear una solicitud nueva (D14)
- [ ] Número de cuatro dígitos de la serie de remisiones, sin duplicados
- [ ] Estado inicial "En preparación" (propuesta de estados, #17)
- [ ] Requiere conexión (D11)

**Pendiente con ILUX:** P3, ¿solo sobre solicitudes autorizadas? ¿Puede llevar elementos que no estaban en la solicitud?
EOF
poner_etiqueta 41 "decisión pendiente"

editar 42 "[§7.4] Entregas parciales y cierre del despacho" dod <<'EOF'
**Requisito (§7.4) con D5 y D14:** una solicitud puede generar varias remisiones en fechas distintas, cada una con su número y su QR.

- [ ] Saldo pendiente por elemento (columna P del formato)
- [ ] Al generar una remisión, almacén marca si es la última → la solicitud pasa a "Remisionada completamente"
- [ ] La solicitud original sigue disponible para consulta
- [ ] Requiere conexión (D11)
EOF

editar 43 "[§7.5, D15] Despachar remisión: conductor en texto libre" dod <<'EOF'
**Requisito (§7.5) con D15 y D16 (10 dic):** la remisión ya no se asigna a una persona. Almacén la despacha indicando quién la transporta, y quien escanea el QR en la obra es quien recibe (#48).

- [ ] Campo "Conductor" de texto libre, obligatorio al despachar (a veces lo lleva un operario en moto)
- [ ] Mientras se escribe, sugiere nombres ya usados, sin obligar a elegir de una lista
- [ ] El nombre del conductor queda en la remisión, en la bitácora y en el PDF, por si hay un siniestro en el trayecto
- [ ] La remisión pasa a "Despachada" (propuesta de estados, #17)
- [ ] Aviso en vivo al solicitante: remisión despachada (propuesta)
- [ ] Sin asignación ni reasignación (D6 reemplazada por D16)
- [ ] Requiere conexión (D11)

**Pendiente con ILUX:** P5, ¿solo el nombre del conductor o también placa o medio de transporte?
EOF
poner_etiqueta 43 "decisión pendiente"
nota_una_vez 43 "La remisión ya no se asigna a una persona (D16, reunión del 10 dic). Este issue pasa a ser el despacho con el nombre del conductor en texto libre (D15); se quitaron la lista de conductores y la reasignación."

editar 44 "[D7] Modificar, anular o marcar siniestro en una remisión ya generada" dod <<'EOF'
**Decisión D7:** si el técnico no registró la novedad al recibir, almacén puede modificar la remisión después de generada.

Salvaguardas acordadas:
- [ ] Motivo obligatorio
- [ ] Cada cambio crea una versión nueva; la original y su firma de recepción quedan intactas
- [ ] Aviso al receptor, en vivo y en su bandeja
- [ ] El PDF muestra la versión y la fecha de la modificación (#45)
- [ ] Anular con motivo; el número no se reutiliza
- [ ] Estado de excepción por siniestro o no entrega, marcado por almacén o la líder, con motivo (propuesta, P4)
- [ ] Requiere conexión (D11)
EOF
poner_etiqueta 44 "decisión pendiente"

editar 45 "[§11.1] PDF de remisión sobre el formato OP-I-F-01 y Excel" dod <<'EOF'
**Requisito (§11.1) con D10, D15 y D25:** parte del formato manual OP-I-F-01, versión 03 (se conserva el código).

- [ ] Encabezado con número, código, versión, vigencia, logo y datos de contacto tomados de la configuración de la empresa (@CONFIG@)
- [ ] Fecha, Señor(es) = cliente y N° del proyecto o servicio, heredados de la solicitud
- [ ] Tabla Cant · Und · Material · E · R · P · D (enviado, recibido, pendiente; devolución vacía hasta la fase 2)
- [ ] SIN valor unitario ni total
- [ ] Observaciones; entregado por; conductor (D15); recibido por, con firma, novedades y fecha de recepción
- [ ] QR con identificador firmado que no da información sin iniciar sesión
- [ ] El PDF oficial se guarda con su versión y no se sobrescribe; los de consulta se generan al pedirlos (D25)
- [ ] Excel individual
EOF

editar 46 "Retirar el flujo viejo de remisión, /verificar público y lo que sale de V1" <<'EOF'
Cuando el flujo nuevo funcione de punta a punta:

- [ ] Quitar "Nueva remisión" por escaneo con firma en el celular de almacén
- [ ] Quitar la página pública `/verificar/<id>` (§14: el QR no da acceso libre)
- [ ] Ocultar Herramientas/devoluciones y el panel de indicadores (fase 2), conservando el código
- [ ] Quitar el modelo `Empleado` cuando #20 lo haya migrado
- [ ] Datos de demo viejos: migrar o descartar
EOF

# ---------- Épica 4 ----------
editar 47 "Épica 4 · Recepción con QR y firma" <<'EOF'
Fase 4 (etapas 6 y 7 del §15): el conductor entrega el QR; el operativo o ingeniero que lo escanea con su sesión revisa elemento por elemento y firma (D16). Funciona sin señal (D11).

**Cierra con:** Demo 2 a ILUX — flujo completo, de la solicitud a la firma (milestone `v1.0-β`).
EOF

editar 48 "[§8.1, D16] Recibir al escanear el QR: quien escanea es el receptor" dod <<'EOF'
**Requisito (§8, §8.1, §14) con D16 (10 dic):** la remisión no se asigna; el operativo o ingeniero que escanea el QR con su sesión queda registrado como receptor.

- [ ] Escanear el QR desde la app (reutiliza el escáner); el QR lleva un identificador firmado
- [ ] Sin sesión no se ve nada
- [ ] Queda registrado como receptor quien escanea y firma
- [ ] Si otro ya la recibió, se muestra "ya recibida por …" y no deja firmar de nuevo (propuesta, P2)
- [ ] Sin señal: funciona con las remisiones descargadas en el celular (D11, #25)
- [ ] Muestra el listado completo de elementos

**Pendiente con ILUX:** P2, ¿cualquier operativo o ingeniero puede recibir cualquier remisión, o solo el solicitante?
EOF
poner_etiqueta 48 "decisión pendiente"
nota_una_vez 48 "Ya no hay usuario asignado ni lista \"Mis entregas\" (D16): recibe quien escanea el QR que entrega el conductor."

editar 49 "[§8.2] Confirmación elemento por elemento y novedades" dod <<'EOF'
**Requisito (§8.2) con D10 y D11:** cada elemento se marca Recibido o Recibido con novedad.

- [ ] Con novedad se habilita la descripción (daño, cantidad distinta o faltante, incompleto, condiciones distintas)
- [ ] Con novedad se escribe también la cantidad real recibida (columna R del formato; incluida en el alcance propuesto, P7)
- [ ] Funciona sin conexión en la obra (D11)
EOF

editar 50 "[§8.3] Firma de recepción ligada a la sesión" dod <<'EOF'
**Requisito (§8.3, §17) con D7, D11 y D16:** la firma se hace en pantalla y siempre se puede firmar, aunque haya novedades.

- [ ] Registra usuario, fecha y hora, número de remisión, elementos, novedades y firma
- [ ] La firma queda ligada al usuario autenticado; nadie firma en nombre de otro
- [ ] Se puede firmar sin señal y se sincroniza al volver (D11)
- [ ] Estado "Recibida" o "Recibida con novedades"
- [ ] La recepción firmada no se modifica; las correcciones van por #44
- [ ] Aviso en vivo a almacén y a la líder
EOF

editar 51 "[§11.1] PDF de soporte de recepción" dod <<'EOF'
**Requisito (§11.1) con D25:** soporte de recepción de materiales en PDF y Excel. Es evidencia: si cambia la plantilla, el documento firmado no cambia.

- [ ] Elementos con su estado, cantidad recibida y novedades; firma, fecha y hora, receptor
- [ ] Se genera al quedar firmada (o al sincronizar, si se firmó sin señal) y se guarda sin cambios, con su versión
- [ ] Datos del formato desde la configuración de la empresa; pedir a SIG el código y la versión
- [ ] Excel
EOF

# ---------- Épica 5 ----------
editar 52 "Épica 5 · Reportes, trazabilidad, avisos y autogestión" <<'EOF'
Fase 5 (etapa 9 del §15): exportaciones, historial y bitácora, centro de avisos, búsqueda y los paneles para que la empresa se administre sola (D19).
EOF

editar 53 "[§11.2] Excel consolidado con filtros" dod <<'EOF'
**Requisito (§11.2):** reportes de solicitudes y remisiones de un periodo, en columnas organizadas.

- [ ] Filtros: fechas, proyecto, cliente, solicitante, conductor, receptor, estado, número de servicio y materiales
- [ ] Se genera cuando se pide (D25)
- [ ] Requiere conexión (D11)
EOF

editar 54 "[§12] Historial de una solicitud o remisión y bitácora con filtros" dod <<'EOF'
**Requisito (§12) con D12 y D19:** línea de tiempo leída de la bitácora: quién hizo qué y cuándo, con valor anterior y nuevo.

- [ ] Historial por solicitud o remisión, visible según el perfil
- [ ] Bitácora general con filtros (usuario, fecha, acción) para el administrador y Diana
EOF

editar 55 "[§13] Centro de avisos: bandeja, contador y avisos perdidos" dod <<'EOF'
**Requisito (§13) con D22:** avisos dentro de la app, no por correo (el correo queda para la fase 2, #11). La base en vivo se construye en @AVISOS@; aquí se completa la experiencia.

- [ ] Bandeja de avisos con leídos y no leídos, y contador en el menú por perfil
- [ ] Eventos: nueva solicitud, devuelta, cotización aprobada, autorizada, disponible para almacén, remisión despachada, recepción firmada o con novedades
- [ ] Al volver la señal se muestran los avisos que llegaron mientras tanto
- [ ] Sin "herramientas pendientes de devolución" (nota a mano)
EOF

editar 56 "[§14] Búsqueda y filtros en todas las listas" dod <<'EOF'
**Requisito (§14):** búsqueda y filtros en solicitudes, remisiones y recepciones.
EOF

# ---------- Épica 6 ----------
editar 57 "Épica 6 · Producción: calidad, despliegue y entrega a ILUX" <<'EOF'
Fase 6 (etapa 10 del §15): despliegue en DigitalOcean a nombre de ILUX (D24), respaldos (D25), prueba de carga y de seguridad (D18, D26), pruebas de aceptación, manuales y entrega con acta (D28).

**Cierra con:** V1 en producción y acta firmada (milestone `v1.0 Producción`).
EOF

editar 2 "[D26] Revisión de seguridad antes de producción" <<'EOF'
La app la va a usar una empresa real: la seguridad es prioridad. Lista de verificación antes de producción (D26):

- [ ] La base de datos no tiene acceso público y solo acepta la app
- [ ] `manage.py check --deploy` sin advertencias (@SESION@)
- [ ] Doble factor activo para administrador, líder y Diana
- [ ] Pruebas automáticas de permisos para cada perfil
- [ ] Escaneo OWASP ZAP sin hallazgos altos (@CARGA@)
- [ ] pip-audit y npm audit sin vulnerabilidades altas (@CI@)
- [ ] Clave secreta y contraseña de la base rotadas para producción
- [ ] Ninguna clave real en el repo ni impresa por los scripts (`iniciar.*` muestra la clave del admin de prueba)
- [ ] El QR no da información sin sesión y la firma queda ligada al usuario
- [ ] Restauración de un respaldo probada y documentada (#58)
- [ ] Alertas de caída y de errores llegando al equipo y a Tecnología de ILUX
- [ ] Política de tratamiento de datos de ILUX revisada (Ley 1581)
- [ ] Repositorio privado antes de producción (T1)
EOF

editar 4 "Pruebas de aceptación con ILUX y guion de cada demo" <<'EOF'
**Decisión D28:** la entrega se hace con acta firmada, sin aceptación automática; el soporte y la garantía empiezan con la aceptación.

- [ ] Casos de prueba de aceptación por perfil, sacados del documento de requerimientos y de `docs/decisiones.md`
- [ ] Casos sin señal en celular (D11) y de tiempo real (D22)
- [ ] Datos de demostración realistas
- [ ] Guion corto para la Demo 1 (solicitudes) y para la demo del flujo completo
- [ ] Piloto con el grupo de técnicos
- [ ] Resultados anexos al acta (@ENTREGA@)
EOF

editar 5 "Cargar la base de datos definitiva de materiales" <<'EOF'
Hoy se usa la base de prueba. Compras y Almacén entregará la definitiva con lo que sí se usa.

- [ ] Recibir el archivo (es parte de la información inicial, @ARRANQUE@)
- [ ] Unidades tomadas de esa base (D13)
- [ ] Cargarla con el importador del panel de catálogo (@CATALOGO@)

Bloqueado hasta recibir el archivo.
EOF

editar 9 "[D24] Despliegue en DigitalOcean App Platform con cuentas de ILUX" <<'EOF'
**Decisión D24 (13 dic):** ver `docs/adr/0005`.

- [ ] Cuenta de DigitalOcean a nombre de ILUX y pagada por ILUX; el equipo entra como miembro (P11)
- [ ] App Platform de 1 GiB en Nueva York; PostgreSQL y Valkey gestionados en la misma red privada
- [ ] Entorno de pruebas con base de desarrollo
- [ ] Despliegue desde GitHub con aprobación y opción de volver a la versión anterior
- [ ] Secretos solo en las variables del proveedor
- [ ] Subdominio (por ejemplo `scm.ilux.com.co`), HTTPS y WSS (P12)
- [ ] Monitoreo con DigitalOcean Uptime y Sentry; alertas al equipo y a Tecnología de ILUX
- [ ] Nada permanente en el disco de App Platform (D25)
- [ ] Pasar a 2 GiB solo si la prueba de carga lo pide (@CARGA@) y con aprobación de ILUX
EOF
quitar_etiqueta 9 "decisión pendiente"
nota_una_vez 9 "Decidido: DigitalOcean App Platform con PostgreSQL y Valkey gestionados, cuentas a nombre de ILUX (D24). Se quitó la etiqueta \"decisión pendiente\"."

editar 12 "Manuales (usuario por perfil, administrador y técnico) y capacitación" <<'EOF'
**Decisión D19:** los manuales son parte de la autogestión.

- [ ] Manual de usuario por perfil y videos cortos
- [ ] Manual del administrador: usuarios, proyectos, catálogo, configuración y exportación
- [ ] Manual técnico: desplegar, restaurar un respaldo, rotar claves y quitar un acceso
- [ ] Sesiones de capacitación por perfil
- [ ] Entregados con el acta (@ENTREGA@)
EOF

editar 58 "[§17] Respaldo y recuperación de la información" <<'EOF'
**Requisito (§17) con D12 y D25:** regla 3-2-1 (tres copias, dos medios, una fuera).

- [ ] Respaldo diario automático de PostgreSQL con 7 días y punto en el tiempo (DigitalOcean)
- [ ] Copia externa semanal cifrada en otro proveedor, guardada 12 semanas
- [ ] Prueba de restauración trimestral con un acta corta; la primera, antes de producción
- [ ] Respaldo antes de cada migración en producción
- [ ] Metas propuestas: perder como máximo minutos de datos y volver a operar en menos de 4 horas
- [ ] Medir el tamaño real de firmas y PDF y su crecimiento
EOF

if [ "$(gh issue view 10 -R "$REPO" --json state --jq .state)" = "OPEN" ]; then
  gh issue close 10 -R "$REPO" --reason completed --comment "**$MARCA.** Calculado en la propuesta del 13 dic: la infraestructura (DigitalOcean y copia externa) la paga ILUX directamente al proveedor, y el mantenimiento después del soporte incluido va en la propuesta. Los valores no se publican en este repo porque es público." >/dev/null
  echo "  x #10 cerrado" >&2
fi
nota_una_vez 11 "Sigue en la fase 2. En la V1 la contraseña olvidada la restablece la líder o el administrador (D19, #20); la recuperación por correo (SMTP) sería un módulo opcional."

# =====================================================================================
echo "3/4 Orden de los sub-issues" >&2
ordenar "$E0" 15 16 "$N_ARRANQUE" 17 1
ordenar "$E1" "$N_ASGI" 23 "$N_SESION" "$N_CI" 19 20 21 22 "$N_CONFIG" 24 25
ordenar "$E2" 27 "$N_PROYECTOS" 28 29 30 31 "$N_AVISOS" 32 33 34 35 36 37
ordenar "$E6" 9 58 "$N_CARGA" 2 5 4 12 "$N_ENTREGA" 10

# =====================================================================================
echo "4/4 Milestones y Project" >&2
milestone_desc "$M_ALFA"  "Fases 0, 1 y 2: arranque, fundaciones y Módulo 1 (solicitudes). Cierra con la Demo 1 a ILUX. La fecha se fija el día del arranque, dentro de los 40 días de la propuesta (D28)."
milestone_desc "$M_BETA"  "Fases 3 y 4: almacén, remisiones y recepción con QR. Cierra con la demo del flujo completo; es un hito de entrega de la propuesta (D28)."
milestone_desc "$M_PROD"  "Fases 5 y 6: reportes, autogestión, seguridad, carga, despliegue y entrega. Cierra con la V1 en producción y el acta firmada (D28)."
milestone_desc "$M_FASE2" "Después de la V1: devoluciones con SAG, indicadores de gerencia, avisos por correo, herramientas sin código. Se cotiza aparte."

if gh project field-list "$PROJECT" --owner "$OWNER" --format json --jq '.fields[].name' 2>/dev/null | grep -Fxq "Horas reales"; then
  echo "  = el campo Horas reales ya existía" >&2
else
  gh project field-create "$PROJECT" --owner "$OWNER" --name "Horas reales" --data-type NUMBER >/dev/null \
    && echo "  + campo Horas reales en el Project" >&2 \
    || echo "  ! no pude crear el campo Horas reales: créalo a mano en el Project (tipo número)" >&2
fi

echo >&2
echo "Listo. Issues nuevos: #$N_ARRANQUE #$N_ASGI #$N_SESION #$N_CONFIG #$N_CI #$N_PROYECTOS #$N_AVISOS #$N_CATALOGO #$N_CARGA #$N_ENTREGA" >&2
