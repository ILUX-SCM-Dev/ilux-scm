# SCM — Requerimientos funcionales V1 (resumen) y roadmap

Fuente: "Documento maestro de requerimientos funcionales" de ILUX Ingeniería S.A.S. (v1.0, nov 2026), con las notas a mano de la reunión del 1 dic 2026, y los cambios acordados el 10, 11 y 13 dic. Las secciones (§) son las del documento original. Los cambios posteriores al documento se marcan con su decisión (`Dxx`, ver `docs/decisiones.md`).

## Alcance general (§1–3)
- Dos módulos conectados: (1) solicitud de materiales, herramientas, equipos de seguridad y cotizaciones desde la obra; (2) almacén, remisiones y recepción con QR y firma digital.
- Independiente: sin integración con SAG ni otros sistemas; NO maneja inventarios, existencias ni saldos. Ningún valor en pesos.
- Prioridades de calidad: autogestión de la empresa (D19), producto reutilizable con una instalación por cliente (D20), seguridad, capacidad para 30–50 usuarios a la vez (D18) y estabilidad.

## Flujo (§4)
Solicitud en obra → revisión de la líder de servicios → (solo con la casilla Cotización) aprobación del cliente → firma de la líder o de Diana (D2) → preparación en almacén (la solicitud original queda intacta) → una o varias remisiones, también manuales en otro día (D14) → despacho con el nombre del conductor (D15) → el operativo o ingeniero escanea el QR que entrega el conductor y recibe elemento por elemento (D16) → firma y cierre → consulta. Los avisos llegan en vivo (D22).

## Perfiles (§5)
- **Operativo / Ingeniería** (un solo perfil, D1): crear solicitudes, consultar las suyas, recibir al escanear el QR, confirmar elementos, registrar novedades y cantidades recibidas, firmar la recepción. Trabaja sin conexión dentro del alcance de D11.
- **Almacén**: consultar autorizadas, modificar materiales, cantidades y unidades del despacho, generar remisiones (también manuales, D14), entregas parciales, despachar con el nombre del conductor.
- **Conductor**: sin usuario y sin lista; su nombre se escribe en la remisión (D15). Nunca firma por el receptor.
- **Líder de servicios**: revisar, modificar, devolver para corrección, marcar la aprobación del cliente, firmar, consultar y descargar; administra usuarios, proyectos y clientes, y el catálogo (D17, D19, D21).
- **Director operativo** (Diana, D3): firma de autorización (con la de la líder basta), consulta la bitácora.
- **Administrador**: acceso total; configuración de la empresa y exportación completa (D19).
- Ya no existe asignar ni reasignar remisiones (D16).

## Módulo 1 — Solicitud (§6)
- 6.1 Información general: fecha y hora automáticas; fecha requerida (sin hora); **proyecto de una lista con búsqueda** (D21) y cliente que se llena con el proyecto (P9); solicitante automático; número de servicio (entero, separador de miles, en rojo y negrita; P10); número de cotización interna; tipo de solicitud con 4 casillas (Material, Herramientas, Equipo de seguridad, Cotización); actividades enumeradas; observaciones amplias. Sin valor de cotización.
- 6.2 Buscador dinámico por nombre sobre el catálogo; muestra la unidad; lista Código · Elemento · Unidad · Cantidad · Editar/Eliminar. Si falta un elemento, lo crea la líder o el administrador (D17).
- 6.3 Información operativa: técnicos y auxiliares (enteros), horas (decimales), días (entero), horario Diurno/Nocturno, ¿vehículo de la empresa? Sí/No, ¿viáticos? Sí/No. Sin valor de viáticos.
- 6.4 Firmas de la líder y de Diana, solo en su vista. Regla (D2): siempre firma de la líder o de Diana; con la casilla Cotización, además, aprobación del cliente.
- 6.5 Envío a la líder: consecutivo `SOL-AAAA-NNNN` (prefijo configurable), fecha y hora, solicitante, aviso en vivo. Borradores sin límite de tiempo (D8). Sin señal queda "Provisional" hasta sincronizar (D11).
- 6.6 Panel de la líder: número y fecha, proyecto y cliente, solicitante y número de servicio, estado; filtro por estado; las solicitudes se encuentran buscando su número (D1).

## Módulo 2 — Almacén (§7)
- Bandeja de autorizadas, actualizada en vivo; almacén modifica elementos sin justificar y hasta el final (D5); la solicitud original no se sobrescribe; la remisión es un documento aparte ligado a la solicitud y hereda proyecto y cliente (D21).
- Consecutivo de remisiones de cuatro dígitos, sin duplicados, con número inicial configurable (D9).
- Entregas parciales: una solicitud puede generar varias remisiones en días distintos; almacén marca la última (D5). Remisión manual en cualquier día, siempre ligada a una solicitud (D14, P3).
- Despacho: nombre del conductor en texto libre (D15). No hay asignación (D16).
- Correcciones después de generada, con salvaguardas (D7).

## Recepción (§8)
- QR único por remisión con identificador firmado; abrirlo exige sesión (§14, D26).
- Recibe quien escanea con su sesión (D16, P2). Confirma cada elemento: Recibido / Recibido con novedad (+ descripción y cantidad real recibida, P7). Siempre se puede firmar, aunque haya novedades. Funciona sin señal (D11).
- La firma registra usuario, fecha y hora, número de remisión, elementos, novedades y firma. La recepción firmada no se modifica; las correcciones van por D7.

## Devolución de herramientas (§9) — fuera de V1
Nota a mano: "Todavía no (integración con SAG)".

## Estados (§10)
- Solicitud: En elaboración, En revisión, Devuelta para corrección, Pendiente de aprobación del cliente (solo con Cotización), Pendiente de autorización, Autorizada para almacén, En proceso de despacho, Remisionada completamente; más Cancelada (D7).
- Remisión (diseño de la Fase 0, `docs/diseno/02-estados.md`): En preparación → Generada → Despachada → Recibida / Recibida con novedades; más Pendiente de entrega, que marcan almacén o la líder con motivo (D29), y Anulada (D7). Reemplaza "Asignada a conductor" y "Pendiente de recepción", que dependían de la asignación; "Pendiente de entrega" cambia de sentido: ahora es la remisión despachada que no llegó.
- Los cambios de estado son automáticos y avisan en vivo (D22).

## Documentos (§11), auditoría (§12), avisos (§13)
- PDF de solicitud, remisión (formato OP-I-F-01, columnas E/R/P/D, sin valores, D10) y soporte de recepción; los datos del formato salen de la configuración de la empresa. Los PDF oficiales se guardan versionados y sin sobrescribir (D25).
- Excel individual y consolidado con filtros: fechas, proyecto, cliente, solicitante, conductor, receptor, estado, número de servicio, materiales.
- Bitácora: quién creó, modificó (valor anterior y nuevo), aprobó, firmó, generó, despachó y recibió; nadie la borra desde la app (D26).
- Avisos dentro de la app y en vivo (D22); sin correo en V1. Sin "herramientas pendientes de devolución".

## Autogestión (D19)
Paneles dentro de la app: usuarios (crear, desactivar, perfil, restablecer contraseña), proyectos y clientes, catálogo con importador, configuración de la empresa (formato, logo, consecutivos, opciones del flujo), exportación completa y bitácora con filtros. Manuales por perfil, del administrador y técnico.

## Segunda fase (§18) — fuera de V1
Indicadores de gestión para gerencia; devoluciones con SAG; avisos por correo.

## Decisiones
Ver `docs/decisiones.md` (D1–D31, pendientes P1–P12 y T1–T4) y `docs/adr/` (arquitectura). Diseño de datos, estados, permisos, API, eventos y sin conexión: `docs/diseno/`.

## Roadmap V1 (orden)
0. **Alineación:** arranque con ILUX (contrato, información, accesos, pendientes), decisiones en `docs/`, diseño del modelo, estados, permisos, eventos y sin conexión; tag `v0.1-prototipo`.
1. **Fundaciones:** ASGI con Channels y Docker; PostgreSQL y Valkey con Docker Compose; sesión segura con cookie; CI completo; perfiles y permisos; usuarios; bitácora; consecutivos; configuración de la empresa; componentes de formulario; base sin conexión.
2. **Módulo 1:** modelo y API de solicitud; proyectos y clientes; formulario; buscador; borrador y envío; avisos en vivo; mis solicitudes; panel de la líder; revisión; firmas; cancelación; PDF y Excel. → Demo 1.
3. **Módulo 2:** bandeja; preparar despacho; generar remisión (también manual); entregas parciales; despacho con conductor; correcciones D7; PDF OP-I-F-01; retirar el flujo viejo. 
4. **Recepción:** recibir al escanear; elemento por elemento; firma; soporte de recepción. → Demo del flujo completo (hito `v1.0-β`).
5. **Reportes y autogestión:** Excel consolidado; historial y bitácora; centro de avisos; búsqueda; panel de catálogo y exportación completa.
6. **Producción:** despliegue en DigitalOcean; respaldos; prueba de carga y OWASP ZAP; revisión de seguridad; base definitiva; pruebas de aceptación; manuales; entrega con acta. → V1 en producción (hito `v1.0 Producción`).

Plazo (D28): dos meses de implementación, tentativamente enero y febrero de 2027, desde la formalización del contrato y la disponibilidad de la información y los accesos iniciales; objetivo interno del equipo, 40 días. Las fechas de los milestones se fijan el día del arranque.
