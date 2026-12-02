# Decisiones con ILUX — V1

Registro de las preguntas abiertas del documento de requerimientos (§17) y de las notas a mano de la reunión.
Regla (§19): cualquier cambio a una regla del proceso lo revisa y aprueba ILUX antes de programarlo.
Cuando se agregue una decisión nueva: número siguiente, fecha y quién respondió.

| # | Tema | Decisión | Fecha |
|---|---|---|---|
| D1 | Notas a mano del documento | Operativo e Ingeniería son un solo perfil. El conductor no tiene usuario: almacén lo elige de una lista corta al asignar. Se elimina "valor de cotización" y "valor de viáticos". Tipo de solicitud tiene 4 casillas (Material, Herramientas, Equipo de seguridad, Cotización). Las firmas solo aparecen en la vista de la líder y del director. Las solicitudes se encuentran buscando su número (las listas no muestran todo). El panel de la líder filtra por estado. Devolución de herramientas fuera de V1. | 2026-12-01 |
| D2 | "2 tipos de solicitud" | Con la casilla Cotización pasa por aprobación del cliente. Sin ella es un servicio ya aprobado: se salta ese paso, pero igual necesita la firma de la líder o del director para ir a almacén. | 2026-12-01 |
| D3 | Director operativo | Perfil propio (lo tiene Diana). | 2026-12-01 |
| D4 | Proyecto y Cliente | Texto libre con largo máximo. Sugerencia técnica: autocompletar con valores ya usados para que los filtros de reportes no fallen por tildes o mayúsculas. | 2026-12-01 |
| D5 | Cierre del despacho | Almacén puede editar el despacho hasta el final. Al generar una remisión marca si es la última; con eso la solicitud pasa a "Remisionada completamente". | 2026-12-01 |
| D6 | Quién recibe | Solo el usuario asignado a la remisión. Reasignar solo lo pueden hacer Diana (director operativo) y la líder de servicios. | 2026-12-01 |
| D7 | Cuando algo sale mal | Remisión con error: el técnico registra la novedad al recibir (si no lo hace, se perjudica él). Si no la registró, almacén puede modificar la remisión después de generada, con salvaguardas: motivo obligatorio, versión nueva, la original y su firma quedan en el historial, aviso al receptor y el PDF muestra la versión. Solicitud cancelada: estado "Cancelada" con motivo; el número no se reutiliza. Número inicial equivocado: solo el administrador lo corrige, solo hacia adelante, y queda en la bitácora. | 2026-12-01 |
| D8 | Borradores | Sí existen y pueden quedarse en borrador indefinidamente. | 2026-12-01 |
| D9 | Número de remisión | Cuatro dígitos. Al lanzar la app se arranca en el número en que vaya ILUX ese día (el formato manual del 1 dic 2026 ya iba en 5121), así que el número inicial es configurable. | 2026-12-01 |
| D10 | Formato del PDF de remisión | Se parte del formato manual OP-I-F-01, versión 03, vigencia 23/09/2023 (se conserva el código). Columnas E = enviado, R = recibido, P = pendiente, D = devolución (vacía hasta fase 2). Se quitan "valor unitario" y "total": la app no maneja valores en pesos. | 2026-12-01 |
| D11 | Modo sin conexión | Todas las funciones deben servir sin conexión y sincronizar al volver la señal. Lo creado sin señal se ve como "Provisional" y recibe su número oficial (SOL o remisión) y su PDF al sincronizar. | 2026-12-01 |
| D12 | Históricos y respaldo | Los históricos se ven según perfil y permisos. Respaldo: copia diaria automática (propuesta del equipo). | 2026-12-01 |
| D13 | Unidad "global" | Era un ejemplo del documento; las unidades salen de la base definitiva de materiales de Jorge. | 2026-12-01 |

## Propuestas pendientes de respuesta

- **Cantidad recibida:** en "Recibido con novedad" el técnico escribe también la cantidad real recibida (alimenta la columna R del formato).
