# 05 · Alcance sin conexión (D11, ADR 0006, aceptado en P1)

## Qué se puede hacer sin señal

| Sin señal | Requiere señal (la pantalla lo dice) |
|---|---|
| Consultar catálogo, proyectos y remisiones descargados | Autorizar, devolver, aprobar, cancelar |
| Crear y editar solicitudes (quedan "Provisional") | Asignar números oficiales (solicitud y remisión) |
| Enviar una solicitud (queda en cola; el número llega al sincronizar) | Preparar, generar, despachar, modificar o anular remisiones |
| Escanear el QR de una remisión descargada | Paneles de administración y configuración |
| Confirmar elementos, registrar novedades y cantidades | PDF y Excel oficiales |
| Firmar la recepción | Avisos en vivo |

## Qué se guarda en el celular (IndexedDB)

| Almacén local | Contenido | Se actualiza |
|---|---|---|
| `catalogo` | Elementos activos: id, código, nombre, unidad, tipo | Con el paquete (al iniciar sesión, al volver la señal y con los avisos), pero solo baja si cambió: el celular manda la huella del que tiene (AUD-81) |
| `proyectos` | Proyectos no archivados con su cliente | Igual, con `proyectos.cambio` |
| `remisiones` | **Solo para perfil OPE:** remisiones Despachadas o Pendientes de entrega, aunque su proyecto ya esté archivado (AUD-108), con sus elementos de la versión vigente. Sin firmas ni datos de otras personas, salvo el nombre del conductor | Paquete al iniciar sesión y con `remision.despachada` / `recibida` / `anulada` / `modificada` |
| `solicitudes` | Las del usuario: borradores, devueltas y las últimas enviadas | Al abrir "Mis solicitudes" con señal |
| `mis_solicitudes_<usuario>` | Todo lo descargado de "Mis solicitudes": la primera página, las siguientes ("Ver más") y lo que trajo una búsqueda. Una entrada por solicitud (la versión más nueva gana), ordenadas por fecha, con un tope de 300 (AUD-17) | Cada vez que llega algo con señal; una búsqueda suma, no reemplaza |
| `solicitud_<usuario>_<id>` | El detalle de una solicitud ya vista, y el de los borradores y devueltas al cargar "Mis solicitudes" (#32). Solo se descarga si la lista trae una versión más nueva que la copia | Al abrir el detalle o la lista con señal y después de cada acción de revisión |
| `__sesion_local` | Marca de la sesión local; cambia al cerrar sesión o cambiar de cuenta (AUD-19) | Al borrar la copia |
| `solicitud_en_curso_<usuario>` | La solicitud que se está llenando, con su UUID, antes de guardarla (#28) | Con cada cambio en el formulario; se borra al cerrar sesión |
| `a_medias_<usuario>_recibir_<remisión>` | Lo marcado y escrito al recibir una remisión que aún no se ha firmado, con la remisión que se veía (AUD-129). **La firma no se guarda** | Con cada cambio. Se borra al firmar o quedar en Pendientes, al abrirla si ya no se puede recibir y al cerrar sesión |
| `a_medias_<usuario>_preparar_<remisión>`, `…_modificar_<remisión>`, `…_revisar_<solicitud>` | Lo cambiado y sin guardar al preparar un despacho, al modificar una remisión o al modificar una solicitud en revisión, con el documento sobre el que se cambió (AUD-129). Guardar sigue pidiendo señal | Con cada cambio. Se borra al guardar, al descartar los cambios, al abrirlo si ya no se puede cambiar y al cerrar sesión |
| `cola` | Acciones pendientes en orden (ver abajo) | Al hacer algo sin señal |
| `sesion` | Usuario, perfil y hora de inicio de sesión | Al iniciar sesión |

El **logo de la empresa** lo guarda el service worker, aparte de esas tablas (AUD-92). La dirección lleva la huella de la imagen y solo queda el vigente. Es público (sale en el inicio de sesión): no se borra al salir. Si no se alcanzó a guardar, sale el nombre.

Tamaño: con 200+ solicitudes al mes (P8) las remisiones en camino son pocas decenas; el catálogo, unos miles de filas. Cabe de sobra.

Por qué todas las despachadas y no solo las del solicitante: cualquier operativo puede recibir cualquier remisión (P2). El QR lleva un token firmado que el celular no puede verificar sin el secreto del servidor; sin señal se busca la remisión por el identificador del QR en el paquete. Si no está descargada, la pantalla dice "Esta remisión no está en tu celular; necesitas señal para abrirla". El servidor verifica la firma del token al sincronizar.

## Cola de acciones

Cada acción hecha sin señal se guarda así:

```js
{
  id: "uuid de la acción",            // va como Idempotency-Key
  tipo: "solicitud.guardar" | "solicitud.enviar" | "recepcion.crear",
  objetoId: "uuid de la solicitud o recepción",
  datos: { ... },                       // cuerpo de la petición
  creadaEn: "2027-01-20T16:42:10-05:00",
  usuarioId: 12,
  estado: "pendiente" | "enviando" | "hecha" | "rechazada",
  error: null                           // detail y codigo del servidor si se rechazó
}
```

Reglas:
1. Se envía **en orden** y de a una cuando vuelve la señal (evento `online`, al abrir la app y cada 30 s mientras haya pendientes). Si el fallo es pasajero (sin red, 5xx, 401, 408, 429 o 409 `en_proceso`), se reintenta con el mismo UUID y esperas crecientes (5 s, 15 s, 30 s, 1 min, 2 min, 5 min); las siguientes esperan. **Excepción (AUD-135):** si el mismo envío recibe **3 respuestas 500 seguidas**, deja de detener la cola: salen los de otras solicitudes y remisiones, los de la misma esperan, y él se sigue intentando con las mismas esperas. Pendientes dice que no se ha podido enviar y a quién avisar. Sin señal, y con 401, 408, 429 u otro 5xx, la cola se detiene completa. Un 409 se clasifica por su `codigo`, no por el número (AUD-01).
2. El servidor guarda la respuesta de cada `Idempotency-Key` (`AccionSincronizada`); si la misma acción llega dos veces, no se repite. La acción y su respuesta se guardan **en la misma transacción** (también la recepción, AUD-63): si el celular reenvía mientras la primera se procesa, recibe `en_proceso` y reintenta solo.
3. Si el servidor la **rechaza** por una regla (400, 403, 404, 409 `estado` o `version`, 422), la acción queda "rechazada" con el mensaje, no bloquea las demás y la pantalla muestra una lista "No se pudo sincronizar" con qué hacer.
4. Cada acción tiene dueño (`usuarioId`). Solo se envían, se muestran, se cuentan y se descartan las de la cuenta con sesión: si otro inicia sesión en el mismo celular, ve solo cuántas acciones de otra cuenta esperan, sin detalle (AUD-02).
5. Si la sesión **vence**, sus acciones se conservan hasta que la misma persona vuelva a entrar. Al **cerrar sesión** voluntariamente con acciones pendientes, la app avisa "Tienes N acciones sin sincronizar"; cerrar igual borra la copia de datos y las acciones de esa cuenta (D25) y las pierde, pero no toca las de otra cuenta. Se recomienda esperar a tener señal.
6. Un cambio de cuenta en otra pestaña se refleja en todas, y una respuesta del servidor que llegue después de salir o de cambiar de cuenta se descarta.

## Números provisionales

- Lo creado sin señal se muestra "Provisional" con los primeros 6 caracteres de su UUID (`Provisional · 0b7e3a`).
- El número oficial (`SOL-AAAA-NNNN`) lo asigna el servidor al procesar `solicitud.enviar`; el celular lo reemplaza al recibir la respuesta.
- Las remisiones nunca son provisionales: se generan con señal.

## Sesión sin señal

- La sesión vence a las horas configuradas desde que se inició (`sesion_horas` de la configuración de la empresa, 12 por defecto, #63). Sin señal el celular no lo puede comprobar con el servidor, así que usa la hora guardada en `sesion`: pasadas las 12 h, bloquea la app y pide iniciar sesión cuando haya señal. Lo que estaba en la cola se conserva hasta que el mismo usuario vuelva a entrar.
- Abrir la app sin señal exige haber iniciado sesión con señal dentro de ese plazo (ADR 0006).

## Conflictos

| Caso | Qué pasa |
|---|---|
| Dos personas reciben la misma remisión (P2) | Gana la primera firma que llega al servidor (`UNIQUE` en la base). La segunda recibe 409 `ya_recibida` con el nombre y la hora; su celular muestra "Ya la recibió …" y descarta su recepción local. |
| La remisión se anuló mientras estaba sin señal | 409 `anulada`; la pantalla lo explica y avisa a almacén. |
| La remisión se modificó (versión nueva) mientras estaba sin señal | Se acepta la recepción sobre la versión que escaneó (`version_recibida`), queda marcada "recibida sobre la versión N, vigente M" y se avisa a almacén para revisar con el receptor (D7). |
| La remisión se modificó y la señal vuelve **antes de firmar** | La pantalla pasa a la versión nueva sin perder lo escrito (se compara por material). Dice qué cambió, vuelve a preguntar lo agregado y lo «Recibido» que cambió de cantidad, y pide firmar de nuevo (AUD-119, #317). |
| La remisión se modificó **con señal**, mientras se recibe | Lo mismo que en la fila anterior. La pantalla se entera por el aviso `remision.cambio` y lo vuelve a revisar justo antes de enviar. Si esa revisión no responde en 5 segundos, se envía lo firmado y el servidor lo acepta como siempre (AUD-125, #333). |
| Se va la señal con una remisión abierta que no está guardada en el celular | El formulario sigue abierto con lo escrito (#317). Si además se recarga la página, se abre con la copia de lo que se estaba recibiendo (AUD-129). |
| Se sale por el menú, se recarga o el celular cierra la app mientras se recibe | Al volver a abrir la remisión sigue lo marcado y lo escrito, y dice «Seguimos donde ibas. Falta firmar.». Si almacén la cambió, sale el aviso de versión nueva (AUD-129, #342). |
| Se sale mientras se prepara un despacho, se modifica una remisión o se modifica una solicitud en revisión | Al volver a abrirlo los cambios siguen puestos, con «Seguir con mis cambios» y «Empezar de nuevo». Si otra persona lo cambió, se conserva la versión que se veía y sale el aviso de siempre: no se guarda encima (AUD-129, #342). |
| La unidad de un material cambió, o dejó de admitir decimales, mientras estaba sin señal | Se valida con la unidad de la versión que se firmó, no con el catálogo de hoy (AUD-50, #184). |
| La remisión ya estaba Pendiente de entrega | Se acepta (Q4) y queda en la bitácora. |
| Editó una solicitud devuelta sin señal y la líder la canceló | 409 `estado`; la acción queda rechazada con el motivo de la cancelación. |
| El proyecto se archivó mientras estaba sin señal | Una solicitud ya creada se acepta; una nueva con ese proyecto se rechaza con "el proyecto fue archivado, elige otro". |
| Un wifi contesta con su propia página, por ejemplo una que pide aceptar términos | La API siempre contesta JSON: un `200` con otra cosa vale como no tener señal. Lo de la cola se queda y sale después con el mismo UUID (AUD-143, #356). |
| Hora del celular equivocada | Se guarda `firmada_en_dispositivo` como dato informativo; la hora oficial es la de llegada al servidor (`recibida_en`). |

## Pruebas mínimas del #25

- Modo avión: crear solicitud, enviarla, recibir una remisión descargada con firma; volver la señal y ver todo sincronizado sin duplicados.
- Reenviar la misma acción dos veces (simular corte en medio de la respuesta): una sola recepción en la base.
- Dos navegadores reciben la misma remisión sin señal y sincronizan: uno 201, otro 409 con el nombre del primero.
- Cerrar sesión borra IndexedDB.
- **Escrituras protegidas (AUD-19).** Toda descarga toma la marca de la sesión local antes de pedir los datos y escribe en una sola transacción de IndexedDB solo si la marca sigue igual: una descarga que empezó antes de cerrar sesión no puede volver a escribir después. El detalle de una solicitud tampoco se reemplaza con una versión menor (una respuesta vieja que llega tarde).
- **Cuándo se usa la copia (AUD-21).** Solo si el servidor no respondió: sin red, tiempo agotado (20 s para leer, 30 s para guardar) o error 5xx. Un 401, 403 o 404 es una decisión vigente del servidor y la pantalla la muestra; no se cambia por la copia.
- **Respuestas fuera de orden (AUD-18).** En las listas, el panel y el detalle solo se aplica la respuesta de la última consulta (`useConsultaVigente`); "Ver más" se descarta si mientras tanto cambió el filtro.

## Solicitudes sin señal (#31)

- Guardar borrador y enviar usan la misma cola. Si hay señal y nada pendiente de esa cuenta, la acción se hace ya; si falla la red, o ya hay algo pendiente, va a la cola detrás de lo anterior.
- Cada acción lleva la `version` que tendrá la solicitud al llegar: crear la deja en 1 y cada edición o envío aceptado sube exactamente 1 (AUD-07). Así "crear → editar → enviar" hecho sin señal llega en orden y sin choques.
- Mientras está en la cola la solicitud es "Provisional"; el número SOL lo da el servidor al recibir el envío.
- Abrir un borrador ya guardado en el servidor necesita señal la primera vez; desde ahí se sigue editando en el celular.

## Cadenas de una misma solicitud (AUD-08, auditoría 2)

- Cada acción guarda su entidad (`solicitud:<id>`). Las acciones guardadas antes de este cambio la deducen del tipo y la ruta.
- Si una acción de una solicitud se rechaza (por ejemplo, la versión cambió en otro dispositivo o el proyecto se archivó), las siguientes de esa misma solicitud no se envían: quedan **detenidas** con la causa original. Las de otras solicitudes siguen.
- Tampoco se acepta una acción nueva sobre una solicitud con la cadena detenida.
- En Pendientes, **Recuperar en el formulario** (necesita señal) pregunta al servidor la versión y el estado actuales, pone en el formulario lo último que escribió la persona y, solo después de guardarlo en el celular, quita esa cadena de la cola. Si la solicitud ya no se puede editar en el servidor, lo dice y no toca nada.
- Dos pestañas no procesan la cola a la vez (candado del navegador, Web Locks). Lo que llega mientras se envía no espera la siguiente vuelta de 30 s.

## Al enviar (AUD-11)

- El resultado del envío se informa aparte de la limpieza del celular. Si la copia local no se puede borrar, se marca como enviada y no vuelve a aparecer como una solicitud nueva; no hay segundo envío.
- Si no se puede guardar la acción en la cola del celular, la pantalla lo dice como error: nunca se informa como hecho.
