#!/usr/bin/env bash
# Crea las 7 épicas del roadmap V1 con sus sub-issues y reacomoda los issues #1-#12.
# Uso (desde la raíz del repo):  ./scripts/github/5_roadmap_v1.sh
# Córrelo UNA sola vez: si ya existe "Épica 0", se detiene para no duplicar.
#
# Requisitos: gh con sesión iniciada y permiso "project"  (gh auth refresh -s project)
# Antes de correrlo deben existir la etiqueta "épica" y los milestones:
#   "v1.0-α Demo solicitudes", "v1.0-β Flujo completo", "v1.0 Producción", "Fase 2 (post V1)"
set -euo pipefail
REPO="ILUX-SCM-Dev/ilux-scm"
OWNER="ILUX-SCM-Dev"
PROJECT=1
M_ALFA="v1.0-α Demo solicitudes"
M_BETA="v1.0-β Flujo completo"
M_PROD="v1.0 Producción"
M_FASE2="Fase 2 (post V1)"

# ---------- comprobaciones ----------
for m in "$M_ALFA" "$M_BETA" "$M_PROD" "$M_FASE2"; do
  gh api "repos/$REPO/milestones?state=all&per_page=100" --jq '.[].title' | grep -Fxq "$m" \
    || { echo "Falta el milestone: $m" >&2; exit 1; }
done
gh label list -R "$REPO" --limit 100 --json name --jq '.[].name' | grep -Fxq "épica" \
  || { echo "Falta la etiqueta: épica" >&2; exit 1; }
if gh issue list -R "$REPO" --state all --search "Épica 0 in:title" --json number --jq 'length' | grep -qv '^0$'; then
  echo "Ya existe la Épica 0: este script ya se corrió. No hago nada." >&2; exit 1
fi

DOD='**Definición de terminado**
- [ ] Pruebas automáticas nuevas y CI en verde
- [ ] Permisos por perfil revisados en la API y en la pantalla
- [ ] Cambios de datos registrados en la bitácora
- [ ] Funciona sin conexión y sincroniza (D11), si aplica
- [ ] Revisado por otro integrante'

# crear TITULO ETIQUETAS MILESTONE PADRE [dod]   (cuerpo por stdin) -> imprime el número
crear() {
  local body url num id
  body=$(cat)
  [ "${5:-}" = "dod" ] && body="$body"$'\n\n'"$DOD"
  url=$(gh issue create -R "$REPO" --title "$1" --label "$2" --milestone "$3" --body "$body")
  num=${url##*/}
  gh project item-add "$PROJECT" --owner "$OWNER" --url "$url" >/dev/null 2>&1 || true
  [ -n "$4" ] && colgar "$num" "$4"
  echo "  #$num  $1" >&2
  echo "$num"
}
# colgar HIJO PADRE: vuelve al issue HIJO sub-issue de PADRE
colgar() {
  local id
  id=$(gh api "repos/$REPO/issues/$1" --jq .id)
  gh api -X POST "repos/$REPO/issues/$2/sub_issues" -F sub_issue_id="$id" --silent
}

# =====================================================================================
echo "Épica 0 · Alineación" >&2
E0=$(crear "Épica 0 · Alineación: decisiones, modelo y organización" "épica,tipo: docs" "$M_ALFA" "" <<'EOF'
Fase 0 del roadmap V1. Va primero porque casi todas las decisiones con ILUX cambian el modelo de datos.

**Listo cuando**
- [ ] Requerimientos y decisiones D1–D13 en `docs/`
- [ ] Modelo de datos, estados y sincronización diseñados y revisados por los tres
- [ ] Los PR cierran issues solos (`Closes #N`)
- [ ] `main` de antes del cambio etiquetado como `v0.1-prototipo` (lo que ya vio Diana)

Fuente: documento maestro de requerimientos de ILUX (v1.0, nov 2026) y reunión del 1 dic 2026.
EOF
)
D_DOCS=$(crear "Pasar requerimientos y decisiones a docs/" "tipo: docs" "$M_ALFA" "$E0" <<'EOF'
- [ ] `docs/requerimientos-v1.md`: resumen del documento de ILUX con las notas a mano
- [ ] `docs/decisiones.md`: D1–D13 con fecha
- [ ] `docs/flujo-de-trabajo.md`: sección de épicas y sub-issues
EOF
)
D_CLOSES=$(crear "Corregir palabra de cierre en PR: Cierra # → Closes #" "tipo: docs" "$M_ALFA" "$E0" <<'EOF'
GitHub solo reconoce palabras en inglés (`Closes`, `Fixes`, `Resolves`). Por eso el #3 quedó abierto después de mezclar el PR #13 ("Cierra #3").

- [ ] `.github/pull_request_template.md` usa `Closes #`
- [ ] `docs/flujo-de-trabajo.md` explica por qué
EOF
)
crear "Diseño del modelo de datos, estados, permisos y sincronización" "tipo: docs,area: backend,area: frontend" "$M_ALFA" "$E0" <<'EOF' >/dev/null
Diseño en papel antes de programar la Fase 1. Se revisa entre los tres y se guarda en `docs/`.

- [ ] Diagrama entidad-relación: solicitud, elementos, actividades, remisión (con versiones), elementos de remisión, recepción, firma, bitácora, usuarios/perfiles, conductores
- [ ] Estados de la solicitud (§10.1 + Cancelada) y de la remisión (§10.2 + Anulada) con quién puede hacer cada transición
- [ ] Matriz de permisos: perfil × acción (§5, D3, D6)
- [ ] Contrato de la API (rutas, cuerpos, errores) para poder trabajar en paralelo
- [ ] Diseño del modo sin conexión (D11): identificadores creados en el celular, cola de acciones, números provisionales, conflictos
- [ ] Etiquetar el `main` actual como `v0.1-prototipo`
EOF
colgar 1 "$E0"   # README

# =====================================================================================
echo "Épica 1 · Fundaciones" >&2
E1=$(crear "Épica 1 · Fundaciones: perfiles, bitácora, consecutivos y modo sin conexión" "épica,tipo: funcionalidad" "$M_ALFA" "" <<'EOF'
Fase 1 (etapa 1 del §15). Todo lo demás usa estas piezas; meterlas después obliga a rehacer pantallas y permisos.

**Listo cuando** todos los sub-issues están cerrados y el flujo actual sigue funcionando con los perfiles nuevos.
EOF
)
crear "[§5] Perfiles y permisos con grupos de Django" "tipo: funcionalidad,area: backend,area: frontend" "$M_ALFA" "$E1" dod <<'EOF' >/dev/null
**Requisito (§5, D1, D3):** cada trabajador tiene usuario y contraseña individual y permisos según su perfil.

Perfiles: Operativo / Ingeniería (uno solo), Almacén, Líder de servicios, Director operativo, Administrador.

- [ ] Grupos y permisos creados por migración (no a mano)
- [ ] Reemplazar la regla actual `is_staff` (admin/operador) en todas las vistas de la API
- [ ] El menú y las pantallas muestran solo lo que el perfil puede hacer
- [ ] `/api/auth/me/` devuelve el perfil
EOF
crear "[§5, §14] Gestión de usuarios, migrar Empleado a usuario y lista de conductores" "tipo: funcionalidad,area: backend,area: frontend" "$M_ALFA" "$E1" dod <<'EOF' >/dev/null
**Requisito (§5, D1):** la líder de servicios y el administrador crean, editan, activan y desactivan usuarios y les asignan perfil. Los conductores no tienen usuario.

- [ ] Pantalla de usuarios (crear, editar, activar/desactivar, asignar perfil, cédula)
- [ ] Migración: los `Empleado` actuales pasan a ser usuarios (o se descartan si son de demo)
- [ ] Lista corta de conductores (nombre, activo) administrada por almacén/admin
- [ ] Un usuario desactivado no puede iniciar sesión, pero su historial se conserva
EOF
crear "[§12] Bitácora de auditoría" "tipo: funcionalidad,area: backend" "$M_ALFA" "$E1" dod <<'EOF' >/dev/null
**Requisito (§12):** registrar quién creó, modificó (valor anterior y nuevo), aprobó, firmó, generó, asignó y recibió. Los usuarios normales no pueden borrarla.

Se construye en la Fase 1 (el §15 la pone en la etapa 9) para que cada feature registre desde el primer día.

- [ ] Modelo de evento: usuario, fecha y hora, acción, objeto, valor anterior, valor nuevo, IP/dispositivo
- [ ] Función única para registrar eventos, usada por todas las features
- [ ] Solo se agrega: sin editar ni borrar desde la API ni el admin
- [ ] Los eventos hechos sin conexión guardan la hora real del celular y la hora de sincronización
EOF
crear "[§6.5, §7.3] Consecutivos de solicitud y de remisión" "tipo: funcionalidad,area: backend" "$M_ALFA" "$E1" dod <<'EOF' >/dev/null
**Requisito (§6.5, §7.3, §17, D7, D9):** números automáticos, únicos y sin duplicados aunque dos usuarios generen al mismo tiempo.

- [ ] Serie de solicitudes `SOL-AAAA-NNNN`
- [ ] Serie de remisiones de cuatro dígitos con número inicial configurable al lanzar (el formato manual del 1 dic ya iba en 5121)
- [ ] Solo el administrador corrige el número inicial, solo hacia adelante, y queda en la bitácora
- [ ] Un número usado nunca se reutiliza (ni si la solicitud se cancela o la remisión se anula)
- [ ] Prueba automática de concurrencia (requiere PostgreSQL)
EOF
crear "PostgreSQL en desarrollo y en CI" "tipo: infra,area: backend" "$M_ALFA" "$E1" <<'EOF' >/dev/null
SQLite ignora `select_for_update`, que es lo que protege el consecutivo, y producción será PostgreSQL. Mejor encontrar las diferencias ahora.

- [ ] PostgreSQL local con podman/docker y variables de entorno (`DATABASE_URL`)
- [ ] CI con servicio de PostgreSQL
- [ ] README: cómo levantarlo en Fedora
- [ ] Las 50 pruebas actuales pasan en PostgreSQL
EOF
crear "Componentes de formulario reutilizables" "tipo: funcionalidad,area: frontend" "$M_ALFA" "$E1" <<'EOF' >/dev/null
**Requisito (§6.1, §6.3, §14):** campos numéricos con formato automático.

- [ ] Número entero con separador de miles, sin decimales (opción: resaltado en rojo, para número de servicio)
- [ ] Número con decimales (ej. 1,5 horas)
- [ ] Sí / No
- [ ] Fecha sin hora
- [ ] Texto con autocompletar de valores ya usados (D4: proyecto y cliente)
- [ ] Accesibles y cómodos en celular
EOF
crear "[D11] Base del modo sin conexión y sincronización" "tipo: funcionalidad,area: backend,area: frontend" "$M_ALFA" "$E1" dod <<'EOF' >/dev/null
**Decisión D11:** todas las funciones deben servir sin conexión y sincronizar al volver la señal.

Parte de lo que ya hace la app con las remisiones firmadas (UUID creado en el celular + cola). Si al diseñarlo resulta tamaño L, dividir en sub-issues.

- [ ] Cada registro nace en el celular con un identificador propio (UUID)
- [ ] Cola local de acciones que se envía en orden al volver la señal; reintentos sin duplicar
- [ ] Lo creado sin señal se ve como "Provisional" y recibe su número oficial (SOL / remisión) y su PDF al sincronizar
- [ ] El servidor valida cada cambio de estado; si uno ya no es válido, se rechaza y se avisa a quien lo hizo
- [ ] Trabajar sin señal exige haber iniciado sesión con señal en las últimas horas
- [ ] Indicador visible: en línea / sin conexión / pendientes por enviar
EOF

# =====================================================================================
echo "Épica 2 · Módulo 1: Solicitudes" >&2
E2=$(crear "Épica 2 · Módulo 1: Solicitudes y panel de la líder" "épica,tipo: funcionalidad" "$M_ALFA" "" <<'EOF'
Fase 2 (etapas 2 y 3 del §15): el operativo diligencia la solicitud desde la obra y la líder de servicios la revisa, aprueba y firma.

**Cierra con:** Demo 1 a ILUX — la líder y un operativo prueban el formulario real.
EOF
)
crear "[§6, §10.1] Modelo y API de solicitud con estados" "tipo: funcionalidad,area: backend" "$M_ALFA" "$E2" dod <<'EOF' >/dev/null
**Requisito (§6, §10.1, D2, D7, D8):** solicitud con elementos y actividades, y sus estados automáticos.

Estados: En elaboración (borrador, puede quedarse así indefinidamente) → En revisión → Devuelta para corrección → Pendiente de aprobación del cliente → Pendiente de autorización → Autorizada para almacén → En proceso de despacho → Remisionada completamente; más Cancelada (con motivo).

- [ ] Modelos: solicitud, elementos (material, unidad, cantidad), actividades enumeradas
- [ ] Transiciones en el modelo, no en la pantalla, con quién puede hacer cada una
- [ ] D2: sin casilla Cotización se salta "Pendiente de aprobación del cliente", pero igual necesita una firma
- [ ] La solicitud original nunca se sobrescribe (§7.2)
- [ ] Ningún valor en pesos
EOF
crear "[§6.1] Formulario: información general del servicio" "tipo: funcionalidad,area: frontend" "$M_ALFA" "$E2" dod <<'EOF' >/dev/null
**Requisito (§6.1 + notas a mano):**

- [ ] Fecha y hora de la solicitud automáticas, en un mismo renglón
- [ ] Fecha requerida (sin hora)
- [ ] Proyecto o servicio y Cliente: obligatorios, texto libre (D4)
- [ ] Solicitante automático
- [ ] Número de servicio: entero, separador de miles, en rojo y negrita
- [ ] Número de cotización ILUX: entero, separador de miles
- [ ] Tipo de solicitud: 4 casillas independientes (Material, Herramientas, Equipo de seguridad, Cotización)
- [ ] Actividades: agregar varias, enumeradas automáticamente
- [ ] Observaciones: texto amplio que conserva todo
- [ ] SIN campo "valor de cotización" (tachado en la reunión)
EOF
crear "[§6.2] Buscador dinámico de materiales" "tipo: funcionalidad,area: frontend,area: backend" "$M_ALFA" "$E2" dod <<'EOF' >/dev/null
**Requisito (§6.2):** buscar por nombre o parte del nombre sobre el catálogo existente, con coincidencias mientras se escribe.

- [ ] Coincidencias desde pocas letras (sin tildes ni mayúsculas que estorben)
- [ ] Al elegir, muestra la unidad registrada; el usuario escribe la cantidad y pulsa Agregar
- [ ] Lista: Código · Elemento · Unidad · Cantidad · Editar / Eliminar
- [ ] Decimales solo en unidades que lo admiten
- [ ] Funciona sin conexión con el catálogo guardado en el celular
EOF
crear "[§6.3] Formulario: información operativa del servicio" "tipo: funcionalidad,area: frontend" "$M_ALFA" "$E2" dod <<'EOF' >/dev/null
**Requisito (§6.3 + notas a mano):**

- [ ] Número de técnicos, de auxiliares y de días: enteros
- [ ] Cantidad de horas: con decimales (ej. 1,5)
- [ ] Horario: Diurno / Nocturno
- [ ] ¿Requiere vehículo ILUX? Sí / No
- [ ] ¿Se requieren viáticos? Sí / No
- [ ] SIN campo "valor de viáticos" (tachado en la reunión)
EOF
crear "[§6.5] Guardar borrador y enviar a la líder de servicios" "tipo: funcionalidad,area: backend,area: frontend" "$M_ALFA" "$E2" dod <<'EOF' >/dev/null
**Requisito (§6.5, D8):**

- [ ] Guardar como borrador (En elaboración) y retomarlo después
- [ ] Enviar: asigna `SOL-AAAA-NNNN`, registra fecha, hora y solicitante, pasa a "En revisión"
- [ ] Aviso a la líder en su bandeja
- [ ] Sin señal: queda "Provisional" y se envía al sincronizar
EOF
crear "Mis solicitudes (operativo)" "tipo: funcionalidad,area: frontend" "$M_ALFA" "$E2" dod <<'EOF' >/dev/null
**Requisito (§5):** el operativo consulta sus solicitudes y su estado, y corrige las devueltas.

- [ ] Lista de mis solicitudes con estado
- [ ] Búsqueda por número
- [ ] Abrir una devuelta, ver el motivo, corregir y reenviar
EOF
crear "[§6.6] Panel de la líder: lista, filtro por estado y búsqueda por número" "tipo: funcionalidad,area: frontend,area: backend" "$M_ALFA" "$E2" dod <<'EOF' >/dev/null
**Requisito (§6.6 + notas a mano):** cada registro muestra número y fecha de creación, proyecto y cliente, solicitante y número de servicio, y estado.

- [ ] Filtro por estado (nota: "Filtrar por estado: Cotización…")
- [ ] Las listas no muestran todo: una solicitud se encuentra buscando su número (nota "toca buscarla")
- [ ] Se distinguen las que llevan Cotización (aprobar desde cero) de las de servicios ya aprobados (D2)
- [ ] Visible para la líder, el director y el administrador
EOF
crear "[§6.6] Revisar solicitud: modificar y devolver para corrección" "tipo: funcionalidad,area: frontend,area: backend" "$M_ALFA" "$E2" dod <<'EOF' >/dev/null
**Requisito (§6.6, §12):**

- [ ] La líder modifica materiales, cantidades y demás información
- [ ] Cada cambio queda en la bitácora con valor anterior y nuevo
- [ ] Devolver al solicitante con motivo → "Devuelta para corrección" + aviso
EOF
crear "[§6.4] Aprobación del cliente y firmas de autorización" "tipo: funcionalidad,area: frontend,area: backend" "$M_ALFA" "$E2" dod <<'EOF' >/dev/null
**Requisito (§6.4, §6.6, D2 + nota a mano):**

- [ ] La líder marca manualmente "cotización aprobada por el cliente" (sin adjuntar soportes)
- [ ] Firma en pantalla de la líder y del director operativo; ninguna obligatoria al crear
- [ ] Las firmas solo aparecen en la vista de la líder y del director, no en el formulario del operativo
- [ ] Regla: aprobada por el cliente (o sin casilla Cotización, D2) + al menos una firma → "Autorizada para almacén" automáticamente
- [ ] La firma queda ligada al usuario de la sesión (§17)
EOF
crear "[D7] Cancelar una solicitud con motivo" "tipo: funcionalidad,area: backend,area: frontend" "$M_ALFA" "$E2" dod <<'EOF' >/dev/null
**Decisión D7:** si el cliente cancela el servicio, la líder marca la solicitud "Cancelada" con un motivo.

- [ ] Motivo obligatorio
- [ ] Sigue visible en el historial; el número SOL no se reutiliza
- [ ] No se puede cancelar si ya tiene remisiones generadas (o definir qué pasa con ellas)
EOF
crear "[§11] PDF y Excel de la solicitud" "tipo: funcionalidad,area: backend" "$M_ALFA" "$E2" dod <<'EOF' >/dev/null
**Requisito (§11.1, §11.2):** documento organizado y profesional con identificación de ILUX, código, versión y vigencia, consecutivo, información del servicio, responsables, materiales, cantidades, observaciones y firmas.

- [ ] PDF de la solicitud (pedir a SIG el código y versión del formato de solicitud)
- [ ] Excel individual
- [ ] Sale con el número oficial (después de sincronizar)
EOF

# =====================================================================================
echo "Épica 3 · Módulo 2: Almacén y remisiones" >&2
E3=$(crear "Épica 3 · Módulo 2: Almacén y remisiones" "épica,tipo: funcionalidad" "$M_BETA" "" <<'EOF'
Fase 3 (etapas 4 y 5 del §15): almacén recibe las solicitudes autorizadas, prepara el despacho y genera las remisiones.
EOF
)
crear "[§7.1] Bandeja de almacén con solicitudes autorizadas" "tipo: funcionalidad,area: frontend,area: backend" "$M_BETA" "$E3" dod <<'EOF' >/dev/null
**Requisito (§7.1):** número y fecha, proyecto o servicio y cliente, solicitante y fecha requerida, materiales y unidades, observaciones y actividades, firmas de autorización.

- [ ] Solo solicitudes "Autorizada para almacén" o "En proceso de despacho"
- [ ] Búsqueda por número
EOF
crear "[§7.2] Preparar el despacho sin tocar la solicitud original" "tipo: funcionalidad,area: frontend,area: backend" "$M_BETA" "$E3" dod <<'EOF' >/dev/null
**Requisito (§7.2, D5):** almacén cambia cantidades, materiales y unidades, elimina y agrega elementos, sin justificar cada cambio; puede editar hasta el final.

- [ ] Copia de trabajo editable; la solicitud original queda intacta como evidencia
- [ ] Escáner de código de barras opcional para agregar (reutiliza el actual)
- [ ] La solicitud pasa a "En proceso de despacho"
EOF
crear "[§7.3] Generar remisión" "tipo: funcionalidad,area: backend,area: frontend" "$M_BETA" "$E3" dod <<'EOF' >/dev/null
**Requisito (§7.3, D9):** toma proyecto o servicio, cliente, número de servicio, solicitante, fecha y responsable de recibir; los elementos son los preparados por almacén.

- [ ] Número de cuatro dígitos de la serie de remisiones, sin duplicados
- [ ] Relacionada con la solicitud de origen
- [ ] Estado inicial según §10.2
EOF
crear "[§7.4] Entregas parciales y cierre del despacho" "tipo: funcionalidad,area: backend,area: frontend" "$M_BETA" "$E3" dod <<'EOF' >/dev/null
**Requisito (§7.4, D5):** una solicitud puede generar varias remisiones en fechas distintas, cada una con su número y su QR.

- [ ] Saldo pendiente por elemento (columna P del formato)
- [ ] Al generar una remisión, almacén marca si es la última → la solicitud pasa a "Remisionada completamente"
- [ ] La solicitud original sigue disponible para consulta
EOF
crear "[§7.5] Asignar remisión a un operativo o a un conductor" "tipo: funcionalidad,area: backend,area: frontend" "$M_BETA" "$E3" dod <<'EOF' >/dev/null
**Requisito (§7.5, D1, D6):**

- [ ] Entrega directa: se asigna al operativo/ingeniero responsable
- [ ] Entrega con conductor: se elige de la lista corta (sin usuario); el conductor nunca firma por el receptor
- [ ] Reasignar solo lo pueden Diana (director operativo) y la líder de servicios
- [ ] Aviso al asignado
EOF
crear "[D7] Modificar o anular una remisión ya generada" "tipo: funcionalidad,area: backend,area: frontend" "$M_BETA" "$E3" dod <<'EOF' >/dev/null
**Decisión D7:** si el técnico no registró la novedad al recibir, almacén puede modificar la remisión después de generada.

Salvaguardas acordadas:
- [ ] Motivo obligatorio
- [ ] Cada cambio crea una versión nueva; la original y su firma de recepción quedan intactas en el historial
- [ ] Aviso al receptor
- [ ] El PDF muestra la versión y la fecha de la modificación
- [ ] Anular con motivo; el número no se reutiliza
EOF
crear "[§11.1] PDF de remisión sobre el formato OP-I-F-01 y Excel" "tipo: funcionalidad,area: backend" "$M_BETA" "$E3" dod <<'EOF' >/dev/null
**Requisito (§11.1, D10):** parte del formato manual OP-I-F-01, versión 03, vigencia 23/09/2023 (se conserva el código).

- [ ] Encabezado: número, código, versión, vigencia, logo, dirección, teléfono y correo
- [ ] Fecha, Señor(es) = cliente, N° del proyecto o servicio
- [ ] Tabla Cant · Und · Material · E · R · P · D (enviado, recibido, pendiente, devolución vacía hasta fase 2)
- [ ] SIN valor unitario ni total
- [ ] Observaciones, entregado por, recibido por + firma digital, novedades y fecha de recepción
- [ ] QR que identifica la remisión y exige sesión (no da información sin iniciar sesión)
- [ ] Excel individual
EOF
crear "Retirar el flujo viejo de remisión, /verificar público y lo que sale de V1" "tipo: mejora,tipo: seguridad,area: backend,area: frontend" "$M_BETA" "$E3" <<'EOF' >/dev/null
Cuando el flujo nuevo funcione de punta a punta:

- [ ] Quitar "Nueva remisión" por escaneo con firma en el celular de almacén
- [ ] Quitar la página pública `/verificar/<id>` (§14: el QR no debe dar acceso libre)
- [ ] Ocultar Herramientas/devoluciones y el panel de indicadores (fase 2), conservando el código
- [ ] Datos de demo viejos: migrar o descartar
EOF

# =====================================================================================
echo "Épica 4 · Recepción con QR" >&2
E4=$(crear "Épica 4 · Recepción con QR y firma" "épica,tipo: funcionalidad" "$M_BETA" "" <<'EOF'
Fase 4 (etapas 6 y 7 del §15): el operativo escanea el QR desde su sesión, revisa elemento por elemento y firma.

**Cierra con:** Demo 2 a ILUX — flujo completo de la solicitud a la firma.
EOF
)
crear "[§8.1] Abrir la recepción desde el QR o desde Mis entregas" "tipo: funcionalidad,area: frontend,area: backend,tipo: seguridad" "$M_BETA" "$E4" dod <<'EOF' >/dev/null
**Requisito (§8, §8.1, §14, D6):**

- [ ] Escanear el QR desde la app (reutiliza el escáner) o abrir desde "Mis entregas"
- [ ] Sin sesión no se ve nada; solo el usuario asignado puede recibir
- [ ] Muestra el listado completo de elementos
EOF
crear "[§8.2] Confirmación elemento por elemento y novedades" "tipo: funcionalidad,area: frontend,area: backend" "$M_BETA" "$E4" dod <<'EOF' >/dev/null
**Requisito (§8.2):** cada elemento se marca Recibido o Recibido con novedad.

- [ ] Con novedad se habilita la descripción (daño, cantidad distinta o faltante, incompleto, condiciones distintas)
- [ ] Propuesta pendiente de ILUX: con novedad se escribe también la cantidad real recibida (columna R del formato)
- [ ] Funciona sin conexión en la obra
EOF
crear "[§8.3] Firma de recepción ligada a la sesión" "tipo: funcionalidad,area: frontend,area: backend,tipo: seguridad" "$M_BETA" "$E4" dod <<'EOF' >/dev/null
**Requisito (§8.3, §17):** la firma se hace en pantalla y siempre se puede firmar, aunque haya novedades.

- [ ] Registra usuario, fecha y hora, número de remisión, elementos y novedades, firma
- [ ] La firma dibujada queda ligada al usuario autenticado (no se firma en nombre de otro)
- [ ] Estado "Recibida" o "Recibida con novedades" según el caso
- [ ] Se actualiza para almacén, la líder y el administrador
EOF
crear "[§11.1] PDF de soporte de recepción" "tipo: funcionalidad,area: backend" "$M_BETA" "$E4" dod <<'EOF' >/dev/null
**Requisito (§11.1):** soporte de recepción de materiales descargable en PDF y Excel.

- [ ] Elementos con su estado y novedades, firma, fecha y hora, receptor
- [ ] Pedir a SIG el código y versión del formato
EOF

# =====================================================================================
echo "Épica 5 · Reportes y trazabilidad" >&2
E5=$(crear "Épica 5 · Reportes, trazabilidad y avisos" "épica,tipo: funcionalidad" "$M_PROD" "" <<'EOF'
Fase 5 (etapa 9 del §15): exportaciones consolidadas, historial y avisos dentro de la app.
EOF
)
crear "[§11.2] Excel consolidado con filtros" "tipo: funcionalidad,area: backend,area: frontend" "$M_PROD" "$E5" dod <<'EOF' >/dev/null
**Requisito (§11.2):** reportes de solicitudes y remisiones de un periodo, en columnas organizadas.

- [ ] Filtros: fechas, proyecto o servicio, cliente, solicitante, responsable de entrega, estado, número de servicio, materiales
EOF
crear "[§12] Historial de una solicitud o remisión" "tipo: funcionalidad,area: frontend,area: backend" "$M_PROD" "$E5" dod <<'EOF' >/dev/null
**Requisito (§12, D12):** línea de tiempo leída de la bitácora: quién hizo qué y cuándo, con valor anterior y nuevo.

- [ ] Visible según perfil y permisos
EOF
crear "[§13] Bandejas de pendientes y avisos dentro de la app" "tipo: funcionalidad,area: frontend,area: backend" "$M_PROD" "$E5" dod <<'EOF' >/dev/null
**Requisito (§13):** avisos dentro de la app, no por correo (el correo queda para fase 2, #11).

- [ ] Nueva solicitud, devuelta, cotización aprobada, autorizada, disponible para almacén, remisión asignada, pendiente de recepción, recepción finalizada o con novedades
- [ ] Contador en el menú por perfil
- [ ] Sin "herramientas pendientes de devolución" (nota a mano)
EOF
crear "[§14] Búsqueda y filtros en todas las listas" "tipo: mejora,area: frontend,area: backend" "$M_PROD" "$E5" dod <<'EOF' >/dev/null
**Requisito (§14):** búsqueda y filtros de información en solicitudes, remisiones y recepciones.
EOF

# =====================================================================================
echo "Épica 6 · Producción" >&2
E6=$(crear "Épica 6 · Producción: calidad, despliegue y entrega a ILUX" "épica,tipo: infra" "$M_PROD" "" <<'EOF'
Fase 6 (etapa 10 del §15): se valida el proceso completo antes de la implementación definitiva.

**Cierra con:** V1 en producción, usuarios reales capacitados.
EOF
)
crear "[§17] Respaldo y recuperación de la información" "tipo: infra" "$M_PROD" "$E6" <<'EOF' >/dev/null
**Requisito (§17, D12):**

- [ ] Copia diaria automática de la base de datos y de los archivos (firmas, PDF)
- [ ] Prueba de recuperación documentada
- [ ] Quién puede consultar documentos históricos según perfil
EOF

# =====================================================================================
echo "Reacomodando issues #1-#12" >&2
nota() { gh issue comment "$1" -R "$REPO" --body "$2" >/dev/null; }

# #3 CI: ya resuelto por el PR #13
if [ "$(gh issue view 3 -R "$REPO" --json state --jq .state)" = "OPEN" ]; then
  gh issue close 3 -R "$REPO" --reason completed \
    --comment "Resuelto por el PR #13. No se cerró solo porque GitHub solo reconoce \"Closes #N\" en inglés (ver #$D_CLOSES)." >/dev/null
fi

# #6 costos: lo resolvió el documento de requerimientos
gh issue close 6 -R "$REPO" --reason "not planned" --comment "Lo resolvió el documento de requerimientos de ILUX: la app recopila la información para elaborar cotizaciones, sin valores en pesos (se tacharon \"valor de cotización\" y \"valor de viáticos\"), y la cotización automática no se está pidiendo (§17). El trabajo sigue en la #$E2." >/dev/null

# Fase 2 (post V1)
gh issue edit 7 -R "$REPO" --milestone "$M_FASE2" --add-label "bloqueado" >/dev/null
nota 7 "Fuera de la V1. En el documento de requerimientos es el §9 (devolución de herramientas vinculada a la remisión original, con devoluciones parciales), pero en la reunión del 1 dic quedó: \"Todavía no (integración con SAG)\". La columna D (devolución) del formato OP-I-F-01 queda vacía hasta entonces."
gh issue edit 8 -R "$REPO" --milestone "$M_FASE2" >/dev/null
nota 8 "Pasa a fase 2: en la V1 las herramientas y equipos se agregan con el buscador por nombre del §6.2."
gh issue edit 11 -R "$REPO" --milestone "$M_FASE2" >/dev/null
nota 11 "Pasa a fase 2: el §13 pide avisos dentro de la app (sub-issue de la #$E5), no por correo."

# Producción (Épica 6)
for n in 2 4 5 9 10 12; do
  gh issue edit "$n" -R "$REPO" --milestone "$M_PROD" >/dev/null
  colgar "$n" "$E6"
done
nota 2 "Alcance ampliado con el roadmap V1: además de lo de la lista, revisar permisos por perfil en cada endpoint, que el QR no dé información sin sesión (§14) y que la firma quede ligada al usuario autenticado (§17)."
nota 4 "Enfocarlo al flujo nuevo (solicitud → almacén → recepción con QR), incluido el modo sin conexión (D11), con un guion corto para cada demo a ILUX."
nota 5 "Las unidades salen de esta base (D13: \"global\" en el documento era solo un ejemplo). Recordar que el número inicial de remisión se configura el día del lanzamiento (D9)."
nota 9 "PostgreSQL ya entra en la Fase 1 (desarrollo y CI). Aquí queda el servidor de producción, HTTPS y dominio; el respaldo va en su propio sub-issue de la #$E6."
nota 12 "Un manual corto por perfil: operativo/ingeniería, almacén, líder de servicios, director operativo y administrador."

echo >&2
echo "Listo. Épicas: #$E0 #$E1 #$E2 #$E3 #$E4 #$E5 #$E6" >&2
echo "Para el PR de esta rama usa:" >&2
echo "  gh pr create --title \"docs: requerimientos V1, decisiones y Closes # en el flujo\" --body \"Closes #$D_DOCS
Closes #$D_CLOSES\"" >&2
