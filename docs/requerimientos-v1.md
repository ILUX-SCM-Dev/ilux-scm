# ILUX SCM — Requerimientos funcionales V1 (resumen) y roadmap

Fuente: "Documento maestro de requerimientos funcionales" de ILUX Ingeniería S.A.S. (v1.0, nov 2026), escaneado con notas a mano de la reunión del 1 dic 2026. Las secciones (§) son las del documento original.

## Alcance general (§1–3)
- Dos módulos conectados: (1) solicitud de materiales, herramientas, equipos de seguridad y cotizaciones en sitio; (2) gestión de almacén, remisiones y recepción con QR y firma digital.
- Independiente: sin integración con SAG ni otros sistemas; NO maneja inventarios, existencias, entradas, salidas ni saldos. Ningún valor en pesos (valor de cotización y de viáticos fueron tachados en la reunión).

## Flujo (§4)
Solicitud en obra → revisión y cotización (líder de servicios) → aprobación del cliente (marcada a mano por la líder) → autorización interna (firma de la líder O del director operativo) → preparación en almacén (solicitud original intacta) → generación de remisión(es) → entrega (directa o con conductor) → recepción con QR, elemento por elemento → firma y cierre → consulta.

## Perfiles (§5) — con notas a mano
- Operativo e Ingeniería se UNEN en un perfil: crear solicitudes, consultar las suyas, recibir por QR, confirmar elementos, registrar novedades, firmar recepción.
- Almacén: consultar autorizadas, modificar materiales/cantidades/unidades para el despacho, generar remisiones, entregas parciales, asignar remisiones.
- Conductor: SIN perfil ni usuario (confirmado 1 dic 2026). Son pocos: almacén lo elige de una lista desplegable (lista corta administrada) al asignar la remisión. El conductor nunca firma por el receptor.
- Líder de servicios: revisar, modificar, devolver para corrección, marcar cotización aprobada, firmar autorización, consultar/descargar, crear y editar usuarios.
- Administrador: acceso total.
- Director operativo: perfil propio (Diana); firma de autorización (opcional si ya firmó la líder) y puede reasignar remisiones.

## Módulo 1 — Solicitud (§6)
- 6.1 Información general: fecha y hora automáticas; fecha requerida (sin hora); proyecto o servicio (oblig.); cliente (oblig.); solicitante automático; número de servicio (numérico, miles, sin decimales, en rojo y negrita); número de cotización ILUX; tipo de solicitud = 4 casillas independientes: Material, Herramientas, Equipo de seguridad, Cotización (agregada a mano); actividades enumeradas automáticamente; observaciones de texto amplio. SIN valor de cotización.
- 6.2 Buscador dinámico por nombre sobre el catálogo existente; muestra unidad; lista Código · Elemento · Unidad · Cantidad · Editar/Eliminar. Unidades: unidad, metro, global, kilogramo, etc.
- 6.3 Información operativa: n.º técnicos, n.º auxiliares (enteros), horas (decimales), días (entero), horario Diurno/Nocturno, ¿vehículo ILUX? Sí/No, ¿viáticos? Sí/No. SIN valor de viáticos.
- 6.4 Firmas de director y líder; ninguna obligatoria al crear; nota: que esta parte esté solo en la vista de la líder. Regla para enviar a almacén: aprobada por el cliente + al menos una firma.
- 6.5 Envío a la líder: consecutivo SOL-2026-0001, fecha/hora, solicitante, notificación. Nota a mano: "que no se vea directamente, toca buscarla" = las listas no muestran todo; una solicitud se encuentra buscando su número (confirmado).
- 6.6 Panel de la líder: número y fecha, proyecto y cliente, solicitante y n.º de servicio, estado; filtrar por estado (nota). Nota: "son 2 tipos de solicitud: las que toca aprobar desde 0 y las que ya están" = con la casilla Cotización pasa por aprobación del cliente; sin ella es un servicio ya aprobado y salta ese paso (confirmado; falta confirmar con ILUX que siga necesitando una firma).

## Módulo 2 — Almacén (§7)
- Bandeja de autorizadas; modificar elementos sin justificar; la solicitud original NO se borra ni sobrescribe; la remisión es un documento independiente ligado a la solicitud.
- Consecutivo de remisiones independiente, automático, sin duplicados con usuarios simultáneos; el actual de ILUX es 5119 → la siguiente es 5120.
- Entregas parciales: una solicitud puede generar varias remisiones, cada una con consecutivo y QR propio.
- Asignación: directa al operativo/ingeniero, o mediante conductor.

## Recepción (§8)
- QR único por remisión; el operativo lo escanea desde SU sesión; confirma cada elemento: Recibido / Recibido con novedad (+ descripción). La recepción siempre puede firmarse aunque haya novedades.
- Firma en pantalla registra: usuario, fecha y hora, n.º de remisión, elementos y novedades, firma. Descarga en PDF y Excel.
- El QR no debe dar acceso libre a la información ni permitir firmar en nombre del receptor (§14).

## Devolución de herramientas (§9) — FUERA DE V1
Nota a mano: "Todavía no (integración con SAG)".

## Estados (§10)
- Solicitud: En elaboración, En revisión, Devuelta para corrección, Pendiente de aprobación del cliente, Pendiente de autorización, Autorizada para almacén, En proceso de despacho, Remisionada completamente.
- Remisión: En preparación, Pendiente de entrega, Asignada a conductor, Pendiente de recepción, Recibida, Recibida con novedades.
- Cambios de estado automáticos según las acciones.

## Documentos (§11), auditoría (§12), notificaciones (§13)
- PDF: solicitud, remisión (con QR), soporte de recepción; con identificación ILUX, código, versión y vigencia del formato.
- Excel individual y consolidado por periodo con filtros: fechas, proyecto, cliente, solicitante, responsable de entrega, estado, n.º de servicio, materiales.
- Bitácora: quién creó, modificó (valor anterior y nuevo), aprobó, firmó, generó, recibió; usuarios normales no pueden borrarla.
- Notificaciones dentro de la app (nueva solicitud, devuelta, aprobada, autorizada, remisión asignada, pendiente de recepción, recepción finalizada). Sin "herramientas pendientes de devolución".

## Segunda fase (§18) — FUERA DE V1
Indicadores de gestión para gerencia (nota: "herramientas pendientes de devolución → no tener en cuenta").

## Decisiones
Ver `docs/decisiones.md` (D1–D13, respondidas el 1 dic 2026).

## Roadmap V1 (orden)
0. Alineación: decisiones con ILUX, modelo de datos y estados, épicas/issues/milestones, tag v0.1-prototipo.
1. Fundaciones: perfiles y permisos (grupos, incluido Director operativo), usuarios (Empleado → usuario) y lista de conductores sin usuario, bitácora de auditoría, consecutivos (SOL y remisión de 4 dígitos con inicio configurable), PostgreSQL en dev/CI, componentes de formulario, base del modo sin conexión y sincronización. → control: decisiones cerradas.
2. Módulo 1: modelo y API de solicitud, formulario (6.1–6.3), buscador, borrador y envío, mis solicitudes, panel de la líder, revisión/devolución, aprobación y firmas, PDF/Excel. → Demo 1 a ILUX.
3. Módulo 2: bandeja de almacén, preparar despacho, generar remisión, entregas parciales (almacén marca la última), asignación (operativo o conductor de lista), modificar remisión ya generada con salvaguardas (D7), PDF de remisión sobre el formato OP-I-F-01, retirar flujo viejo y /verificar público.
4. Recepción QR: recepción con sesión, ítem por ítem, firma ligada al usuario, soporte de recepción. → Demo flujo completo.
5. Reportes: Excel consolidado, historial, bandejas de avisos, búsqueda y filtros.
6. Producción: seguridad por perfil, pruebas completas, respaldo/infra/costo, base definitiva, manual y piloto. → V1 en producción.

Organización en GitHub (ver `docs/flujo-de-trabajo.md`): épica (issue padre, etiqueta `épica`) → sub-issues por feature, corte vertical S/M, título con la sección del documento (ej. "[§7.4] Entregas parciales") → checklist de criterios de aceptación. Milestones propuestos: v1.0-α Demo solicitudes (fases 0–2), v1.0-β Flujo completo (fases 3–4), v1.0 Producción (fases 5–6), Fase 2 (post V1). Las fechas iniciales (18 dic / mediados de enero / 29 ene) ya no alcanzan por D11; se fijan al cerrar la Fase 1.
