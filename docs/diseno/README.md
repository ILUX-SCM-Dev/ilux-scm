# Diseño de la V1 (Fase 0, issue #17)

Diseño en papel antes de programar la Fase 1. Se revisa entre los tres; lo que se cambie en la revisión se corrige aquí antes de abrir los issues de código. Cita las decisiones de `docs/decisiones.md` (Dxx) y las respuestas de ILUX (Pxx).

| Documento | Qué resuelve | Issues que lo usan |
|---|---|---|
| [01 · Modelo de datos](01-modelo-de-datos.md) | Tablas por módulo (D23), relaciones y reglas que van en la base | #19 #20 #21 #22 #27 #63 #65 y Fases 3–4 |
| [02 · Estados](02-estados.md) | Estados de la solicitud y de la remisión, quién mueve cada uno y qué aviso sale | #27 #33–#36 #39–#44 #48–#50 |
| [03 · Permisos](03-permisos.md) | Matriz perfil × acción y qué ve cada perfil | #19 y todas las pantallas |
| [04 · API y eventos en vivo](04-api-y-eventos.md) | Contrato REST, errores, concurrencia y eventos del WebSocket | #66 y cada issue con API |
| [05 · Sin conexión](05-sin-conexion.md) | Qué vive en el celular, cola, provisionales y conflictos (D11) | #25 #48–#50 |
| [06 · Dónde vive cada dato](06-donde-vive-cada-dato.md) | PostgreSQL, PDF versionados, IndexedDB, Valkey (D25) | #21 #45 #51 #58 |

## Cómo se revisa

1. Cada uno lee los seis documentos y deja comentarios en el PR (o en el issue #17).
2. Las preguntas de abajo se responden entre los tres; las que dependen de ILUX pasan a `docs/decisiones.md` como Pxx.
3. Cuando los tres estén de acuerdo, se marca la última casilla del #17 y se mezcla.

## Preguntas abiertas del diseño

Propuesta del diseño entre paréntesis.

| # | Pregunta | Propuesta | Para |
|---|---|---|---|
| Q1 | ¿Generar la remisión y despacharla son dos pasos o uno? | Dos: "Generada" (número y PDF) y "Despachada" (nombre del conductor). Almacén puede hacerlos seguidos en la misma pantalla. | Equipo |
| Q2 | ¿La líder puede firmar en el mismo paso en que revisa? | Sí: "Aprobar y firmar" la lleva directo a Autorizada (o a aprobación del cliente si tiene Cotización). "Aprobar sin firmar" la deja Pendiente de autorización para Diana. | Equipo |
| Q3 | ¿Quién puede cancelar una solicitud y hasta cuándo? | El solicitante, mientras no la haya autorizado nadie; la líder y el administrador, mientras no tenga remisiones generadas. Siempre con motivo. | ILUX |
| Q4 | ¿Una remisión "Pendiente de entrega" (D29) puede recibirse después si aparece? | Sí: se puede recibir o volver a despachar con otro conductor; queda en la bitácora. | ILUX |
| Q5 | ¿Solo Operativo/Ingeniería recibe, o también la líder o almacén? | Solo Operativo/Ingeniería (D16). | ILUX |
| Q6 | ¿El administrador puede firmar autorizaciones? | No: las firmas son personales (líder o Diana, D2). El administrador ve y configura todo, pero no firma por otros. | ILUX |
| Q7 | ¿La firma de recepción sigue pidiendo cédula? | ~~No: quien recibe es el usuario con sesión (D16), así que la cédula sobra.~~ **Reemplazada por D31 (18 dic):** el usuario puede tener cédula, opcional; quien recibe sigue siendo el usuario con sesión (D16). | Equipo |
| Q8 | ¿El número de solicitud reinicia cada año? | Resuelto en #22 como opción de la configuración ("¿El número de solicitud vuelve a 0001 cada año?"), activa por defecto: `SOL-2027-0001`. El de remisión sigue corrido (D9). | Configuración |
| Q9 | Número de servicio (P10): ¿del proyecto o de cada solicitud? | Se guarda en la solicitud y se sugiere el último usado en ese proyecto, hasta que ILUX responda. | ILUX (P10) |
| Q10 | ¿Los PDF oficiales caben en la base gestionada? | Con 200+ solicitudes al mes (P8) y sus remisiones son del orden de 1–2 GB al año. Se mide en la Fase 3 con PDF reales; la capa de almacenamiento queda desacoplada (D25). | Equipo |
