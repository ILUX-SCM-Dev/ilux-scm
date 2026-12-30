# 04 · Contrato de la API REST y de los eventos en vivo

La API REST es la fuente de verdad; el WebSocket solo avisa (D22, ADR 0003).

## Convenciones de la API

- Base `/api/`, JSON, sesión con cookie y CSRF en todo lo que no sea `GET` (#62). Sin versión en la URL mientras haya un solo cliente (la PWA se publica junto con el servidor).
- Nombres en español y en plural: `/api/solicitudes/`, `/api/remisiones/`.
- Las transiciones de estado son acciones `POST` aparte, nunca un `PATCH` al campo `estado`: `POST /api/solicitudes/{id}/enviar/`.
- Las remisiones viven en `/api/despachos/`. Al retirar el prototipo (#46) se dejó ese nombre: `/api/remisiones/` queda libre y no se reutiliza, para que una acción vieja de la cola de un celular no caiga en otra ruta.
- Listas paginadas de 50 (ya configurado) con `?page=`; filtros por parámetros (`?estado=`, `?numero=`, `?proyecto=`, `?q=`). `q` encuentra varias palabras aunque estén en campos distintos: «norte pérez» sirve si una está en el proyecto y la otra en el nombre de quien pidió (AUD-136).
- **Errores** (formato que ya usa el prototipo):
  ```json
  {"detail": "Texto legible para mostrar", "errores": {"campo": ["mensaje"]}, "codigo": "ya_recibida"}
  ```
  `codigo` es un texto fijo para que la pantalla reaccione sin leer el mensaje. Todo error lo trae (AUD-01): `validacion` (400), `not_authenticated` (401), `permission_denied` (403), `not_found` (404), `version`, `estado`, `en_proceso`, `clave_ajena` (409), `clave_reutilizada` (422), `throttled` (429) y los propios de cada regla (`ya_recibida`, `cambiar_clave`…).
- **Códigos:** 400 datos inválidos o regla de negocio · 401 sin sesión · 403 sin permiso · 404 no existe o no la puede ver (no se distingue, para no revelar números ajenos) · 409 conflicto (versión vieja, ya recibida, estado cambió) · 429 límite de peticiones; el `detail` dice cuántos segundos esperar y el `codigo` sigue siendo `throttled` (AUD-143).
- **Concurrencia:** los recursos editables devuelven `version`. Todo `PATCH` y toda acción mandan la `version` que la pantalla tenía; si falta, 400 `validacion`; si no coincide, 409 `codigo: "version"` y la pantalla recarga el detalle y avisa "alguien más cambió esto". Cada edición o acción aceptada sube la versión exactamente en 1, aunque no cambie nada: así la cola sin conexión sabe qué versión mandar en la siguiente. Hoy lo cumplen solicitudes, proyectos, clientes y la empresa (AUD-07); catálogo y usuarios quedan pendientes (ver riesgos de la auditoría).
- **Sin duplicados:** lo que se crea en el celular lleva su UUID en el cuerpo (`id`) y la cabecera `Idempotency-Key` con el UUID de la acción de la cola. Reenviar la misma acción devuelve la misma respuesta (ver [05](05-sin-conexion.md)). La clave queda atada al usuario y a una huella SHA-256 de método, ruta y contenido: con otra operación responde 422 `clave_reutilizada` sin ejecutar nada (AUD-06). Si dos copias llegan a la vez, una gana y la otra recibe 409 `en_proceso`, que la cola reintenta.

## Rutas

| Ruta | Métodos | Para | Issue |
|---|---|---|---|
| `/api/auth/csrf/`, `login/`, `logout/`, `yo/` | GET / POST | Sesión (ya existe) | #62 |
| `/api/usuarios/` · `{id}/` | GET POST · GET PATCH | Panel de usuarios | #20 |
| `/api/usuarios/{id}/desactivar/` · `activar/` · `restablecer-clave/` | POST | | #20 |
| `/api/configuracion/` · `logo/` | GET PATCH · PUT | Configuración de la empresa | #63 |
| `/api/unidades/` | GET POST PATCH | Unidades | #63 |
| `/api/materiales/?search=&tipo=&grupo=&activo=&todos=` · `catalogo/` · `por-codigo/{codigo}/` | GET POST PATCH | Buscador y panel; `catalogo/` es la copia completa para el celular | #29 #67 |
| `/api/catalogo/importar/` | POST con `vista_previa=1` · POST sin ella para aplicar (`archivo`, `desactivar_faltantes`, `confirmar_archivar`) | Importador. La vista previa trae `grupos_nuevos`; el nombre, el grupo y la unidad quedan en mayúsculas, igual que al crear a mano (AUD-137) | #67 |
| `/api/clientes/` · `/api/proyectos/?q=&archivado=` | GET POST PATCH | Listas con búsqueda | #65 |
| `/api/solicitudes/?mias=1&estado=&numero=&q=&proyecto=&cliente=&cotizacion=&desde=&hasta=&orden=requerida&vence=1&enviada_desde=&enviada_hasta=&remisionada_desde=&remisionada_hasta=&cancelada_desde=&cancelada_hasta=` | GET POST | Mis solicitudes, panel de la líder, bandeja de almacén (`estado=AUTORIZADA,EN_PROCESO_DESPACHO&orden=requerida`: la fecha requerida más cercana primero). Cada fila trae `total_elementos` y `firmas` (quién firmó y cuándo, nunca la imagen). Filtros (#170): `estado`, uno o varios separados por comas; `q`, texto en el número, el proyecto, el cliente (también el de la copia al enviar) o el solicitante; `cliente`, el de la copia o, en borrador, el del proyecto; `cotizacion` `0` o `1`; `desde` y `hasta`, días de Colombia sobre la fecha de creación. Todos solo acotan lo que el perfil ya ve (D12). Un filtro inválido responde 400 `validacion` con `errores` por campo; el detalle no los revisa | #27 #32 #33 #39 #170 |
| `/api/solicitudes/{id}/` | GET PATCH | Detalle y edición | #27 #34 |
| `/api/solicitudes/{id}/enviar/` · `devolver/` · `aprobar-revision/` · `aprobacion-cliente/` · `firmar/` · `cancelar/` | POST | Transiciones (ver [02](02-estados.md)) | #31 #34 #35 #36 |
| `/api/solicitudes/{id}/pdf/` · `excel/` · `historial/` | GET | Documentos e historial. El historial (bitácora de la solicitud, sin IP ni dispositivo) solo lo ven Líder, Director y Administrador; a los demás, 404 | #37 #34 #165 |
| `/api/despachos/?solicitud=&estado=&generadas=1&q=&proyecto=&cliente=&receptor=&desde=&hasta=&recibida_desde=&recibida_hasta=&anulada_desde=&anulada_hasta=` | GET POST | Remisiones nuevas. POST `{solicitud}` abre la preparación (201) o devuelve la que ya estaba abierta (200). Filtros del listado (#46, #171): `estado`, uno o varios separados por comas; `q`, texto en el número, la solicitud, el proyecto, el cliente, el conductor o quién recibió; `cliente`, el copiado en la remisión; `receptor`, el id de quien recibió; `desde` y `hasta`, días de generación; `recibida_desde` y `recibida_hasta`, días de Colombia sobre la firma en el celular o, si no la trae, la llegada al servidor (la regla del PDF y del Excel). Un filtro inválido responde 400 `validacion` con `errores`; el detalle no los revisa. Cada fila trae `recibida_por_nombre` y `recibida_el`. Perfiles con `remision.ver_todas`; al operativo (`remision.ver_propias`) le llegan solo las de sus solicitudes y las que recibió, ya generadas (AUD-106) | #40 #46 #171 |
| `/api/despachos/{id}/` · `descartar/` · `generar/` | GET PATCH · POST | Detalle con lo pedido y lo que falta; editar la copia de trabajo (`version` + `elementos`); descartar; generar (`version` + `es_ultima`). El detalle dice `origen`: `preparacion` (catálogo de hoy), `generada` (foto guardada al emitirla, con `contenido_sha256`) o `actual` (generada antes de la foto, con datos de hoy) (AUD-36) | #40 #41 |
| `/api/tablero/?periodo=semana\|mes\|fechas&desde=&hasta=&proyecto=&cliente=` | GET | Tablero de la directora (D32), solo `tablero.ver`. Una respuesta con todo: `atencion`, `solicitudes` y `remisiones` por estado, `atascos`, `novedades` y `periodo` (cifras, medianas en segundos y semanas). Proyecto y cliente aplican a todo; el periodo (por defecto, este mes), solo a `periodo`. Cada cifra trae `valor`, `lista` y `filtro`: los parámetros exactos de la lista que abre. Se cuenta con las mismas funciones que filtran las listas (`solicitudes/filtros.py`, `remisiones/filtros.py`), así que siempre coinciden. 12 consultas fijas; unos 200 ms con 2.000 solicitudes | #293 |
| `/api/despachos/saldo/?solicitud=` · `/api/despachos/cerrar/` | GET · POST | Saldo de la solicitud entre sus remisiones (pedido, enviado, falta; lo ve quien ve la solicitud). Cerrar el despacho sin otra remisión (`solicitud`, `version` de la solicitud, `motivo` si falta algo) | #42 |
| `/api/despachos/{id}/despachar/` · `/api/despachos/conductores/?q=` | POST · GET | Despachar una remisión generada (`version` + `conductor`, texto libre). Nombres de conductores ya usados, sin repetir, para sugerir (solo almacén) | #43 |
| `/api/despachos/{id}/modificar/` · `anular/` · `no-entregada/` | POST | Modificar con versión nueva (`version`, `motivo`, `elementos`); anular (`version`, `motivo`); Despachada → Pendiente de entrega (`version`, `motivo`). El detalle trae `versiones` (cada una con motivo, autor, fecha y sus elementos de la foto), `version_vigente`, y los datos de anulación y de no entrega. Su `recepcion` dice `version` (la firmada), `firmo_esta_version` y, si es falso, `aviso` con el texto que muestran pantalla, PDF y Excel (RN8, #157) | #44 |
| `/api/despachos/{id}/historial/` | GET | Historial de la remisión desde la preparación: sus registros de la bitácora y los de su recepción (incluido el soporte armado después de la firma), del más viejo al más nuevo, sin IP ni dispositivo. Solo Líder, Director y Administrador (`bitacora.ver`); a los demás, almacén incluido, 404. Consultar no queda registrado | #165 |
| `/api/despachos/{id}/pdf/` · `pdf/?version=N` · `excel/` · `/api/despachos/qr/{token}/` | GET | PDF de consulta de la vigente (con conductor, no entrega y anulación) · PDF oficial de la versión N, guardado al emitirla y nunca sobrescrito (D25) · Excel individual · el QR del PDF: identificador firmado que solo responde con sesión (abre `/r/{token}` en la app) | #45 |
| `/api/recepciones/` | POST | Recibir y firmar (también desde la cola, con Idempotency-Key): `id` (UUID del celular), `remision`, `version` escaneada, `firmada_en`, `elementos` (`RECIBIDO` o `NOVEDAD` con `recibido` y `novedad`), `firma` (PNG). Solo Operativo/Ingeniería (D16, Q5). La primera firma gana (409 `ya_recibida`); anulada → 409 `anulada`; firmada sobre una versión vieja: se acepta y queda marcada | #48 #49 #50 |
| `/api/recepciones/remision/{token}/` | GET | La remisión del QR para recibirla (versión vigente, nombres de su foto, conductor y la recepción si ya la hay). Sin sesión: 401 | #48 |
| `/api/recepciones/{id}/pdf/` | GET | Soporte de recepción: el PDF guardado al recibir (desde la foto de la versión firmada). Las recepciones anteriores lo arman y guardan al primer pedido. Operativo: solo si es de su solicitud o lo recibió (403 si no) | #51 |
| `/api/recepciones/{id}/excel/` | GET | Excel del soporte: se arma al pedirlo desde la misma foto, con las huellas de la firma y del PDF. Mismo permiso | #51 |
| `/api/notificaciones/?no_leidas=1` · `bandeja/?estado=&page=` · `leer/` | GET · GET · POST | Avisos guardados y perdidos: los últimos 50 para la campana, la bandeja completa paginada y marcar como leídos (ver «Notificaciones guardadas») | #55 #66 |
| `/api/bitacora/?usuario=&accion=&modelo=&objeto=&q=&desde=&hasta=&page=` | GET | Bitácora con filtros, de a 50 y del más nuevo al más viejo (`count`, `next`, `previous`, `results`). `usuario` es el id; `accion`, una o varias separadas por comas; `modelo`, la etiqueta (`remisiones.Remision`) o `sistema` para lo que no tiene objeto (inicios de sesión, exportaciones); `objeto`, el id exacto; `q`, texto en el objeto, en el usuario escrito o en el detalle; `desde` y `hasta`, días de Colombia. Cada registro trae fecha, hora del celular, quién, acción, tipo, objeto, cambios, detalle, IP y dispositivo (la cédula sigue enmascarada, D31). Filtro inválido: 400 `validacion` con `errores` por campo. Solo GET (lo demás, 405). Líder, Director y Administrador (`bitacora.ver`); los demás, 403. Consultar no queda registrado | #21 #166 |
| `/api/bitacora/opciones/` | GET | Para los filtros: `acciones` (`valor`, `nombre`), `modelos` presentes en la bitácora y `personas` que aparecen (`id`, `nombre`, `activo`; también las desactivadas). Mismo permiso | #166 |
| `/api/sincronizacion/paquete/?catalogo=` | GET | Lo que el celular guarda para trabajar sin señal. En `catalogo` va la `catalogo_huella` del que ya tiene: si es la misma, el catálogo llega en `null` y el celular conserva el suyo (AUD-81) | #25 |
| `/api/reportes/consolidado/` | GET | Excel consolidado: `desde`, `hasta`, `proyecto`, `cliente`, `solicitante`, `receptor`, `conductor` (contiene), `servicio`, `estado` y `materiales` (listas separadas por comas). Se arma al pedirlo; 400 si un filtro no vale; queda en la bitácora. Perfil con `reportes.ver` | #53 |
| `/api/reportes/personas/` | GET | Quiénes han pedido y quiénes han recibido (id y nombre), para los filtros del reporte. `reportes.ver` | #53 |
| `/api/exportar/` | GET | Exportación completa (administrador), con las hojas «Solicitudes» e «Ítems de solicitud» y la columna «Qué cambió» en la bitácora. Los borradores no salen: son privados de quien los escribe (AUD-138) | #67 |

Retiradas en #46: la remisión del prototipo (`/api/remisiones/…`), sus receptores (`/api/empleados/`) y la verificación pública del QR (`/api/verificar/`, §14: el QR no da acceso libre). `/api/herramientas/…`, `/api/items/…/devolver/` y `/api/resumen/` siguen en el código para la fase 2, pero la app no los muestra. El listado `/api/despachos/` acepta los filtros del historial (ver su fila, #171).

Ejemplo, recibir una remisión:

```http
POST /api/recepciones/
Idempotency-Key: 6f1c…   (UUID de la acción en la cola)

{
  "id": "0b7e…",                 // UUID creado en el celular
  "remision": 5121,
  "version_recibida": 1,
  "firmada_en_dispositivo": "2027-01-20T16:42:10-05:00",
  "firma_png": "data:image/png;base64,…",
  "elementos": [
    {"elemento_remision": 88, "resultado": "RECIBIDO", "recibido": "10"},
    {"elemento_remision": 89, "resultado": "NOVEDAD", "recibido": "7", "novedad": "Llegaron 3 tubos partidos"}
  ]
}
```

Respuestas: `201` con la recepción · `409 {"codigo": "ya_recibida", "detail": "Ya la recibió Ana Pérez el 20/01 a las 4:40 p. m."}` · `409 {"codigo": "anulada"}`.

## Eventos en vivo

Por el canal solo viaja `{"tipo": "...", "id": "..."}` (ya implementado en `notificaciones.eventos.publicar`, #61). La pantalla pide el detalle a la API, que vuelve a revisar permisos. Cada evento que va a un usuario concreto también se guarda en `Notificacion` (#66) para quien estaba sin señal; los que van a un perfil o a todos se guardan una vez por cada usuario activo de ese perfil.

| Tipo | A quién (grupo) | `id` | Qué hace la pantalla |
|---|---|---|---|
| `solicitud.enviada` | `perfil_LIDER`, `perfil_DIRECTOR` | UUID de la solicitud | Agrega al panel; suma al contador |
| `solicitud.devuelta` | `usuario_<solicitante>` | UUID | Aviso "te devolvieron SOL-…" |
| `solicitud.pendiente_autorizacion` | `perfil_DIRECTOR` | UUID | Agrega a "por firmar" |
| `solicitud.autorizada` | `perfil_ALMACEN` | UUID | Entra a la bandeja de almacén. Campana: «Solicitud autorizada para almacén» |
| `solicitud.autorizada_solicitante` | `usuario_<solicitante>` | UUID | Campana: «Tu solicitud fue autorizada» (#174). Sale junto con el anterior: cada uno con el texto de quien lo recibe |
| `solicitud.en_despacho` · `solicitud.remisionada` | `usuario_<solicitante>` (+ `perfil_LIDER` en remisionada) | UUID | Actualiza el estado |
| `solicitud.cotizacion_aprobada` | `usuario_<solicitante>` | UUID | Campana: «El cliente aprobó la cotización» (#55). El director ya recibe `solicitud.pendiente_autorizacion` |
| `solicitud.cancelada` | `usuario_<solicitante>`, `perfil_LIDER` (+ `perfil_ALMACEN` si estaba autorizada) | UUID | Saca de las bandejas |
| `solicitud.cambio` | `usuario_<solicitante>`, `perfil_LIDER`, `perfil_DIRECTOR`, `perfil_ADMIN` (+ `perfil_ALMACEN` si está o estaba en Autorizada, En proceso de despacho o Remisionada) | UUID | Solo refresca: sale en **todo** cambio de estado, también los que no notifican a nadie (por ejemplo, Pendiente de aprobación del cliente). Los destinatarios son quienes pueden ver la solicitud según la API, no una regla nueva (AUD-08) |
| `remision.en_preparacion` | `perfil_ALMACEN` | id de la remisión | Muestra "la está preparando X" |
| `remision.generada` | `usuario_<solicitante>` | id de la solicitud | Campana: lleva a la solicitud. Preparar, descartar, generar y despachar también publican `solicitud.cambio` (AUD-38) |
| `remision.despachada` | `usuario_<solicitante>` | id de la solicitud | Campana: la remisión salió para la obra |
| `remision.despachada` | `usuario_<solicitante>`, `perfil_OPERATIVO` (cualquiera puede recibirla, P2) | id | Actualiza; el celular la agrega a su paquete sin conexión |
| `remision.recibida` · `remision.recibida_novedades` | `perfil_ALMACEN`, `perfil_LIDER`, `usuario_<solicitante>` | id de la solicitud | Campana: lleva a la solicitud; con alguna novedad sale el segundo, para que se note sin abrirla (#55). La recepción también publica `remision.cambio` (Almacén y Operativo), con el que el resto de celulares la borra de su paquete |
| `remision.sin_despachar` | `perfil_ALMACEN` | id de la **remisión** | Alguien escaneó en la obra una remisión que sigue Generada (AUD-109). Uno por remisión, aunque la escaneen varias veces; la campana abre la remisión |
| `remision.pendiente_entrega` · `remision.anulada` · `remision.modificada` | `perfil_ALMACEN`, `perfil_LIDER`, `usuario_<solicitante>` (+ receptor en modificada) | id | Actualiza |
| `catalogo.cambio` · `proyectos.cambio` | `todos` | `"*"` | El celular refresca su copia |
| `sesion.cerrada` | `usuario_<id>` | — | Ya existe como cierre del socket (código 4403) |

### Lado del navegador (#66)

1. Abre `/ws/avisos/` al iniciar sesión.
2. Si se cierra con código 4401 (sin sesión) o 4403 (cerrada por el servidor), **no** reconecta: lleva al inicio de sesión.
3. Cualquier otro cierre: reconecta con esperas crecientes (1, 2, 5, 10, 30 s, con hasta 30 % de azar). Antes de reconectar llama `GET /api/auth/yo/`; si da 401, va al inicio de sesión. (Un rechazo en el saludo del WebSocket el navegador lo ve como un cierre cualquiera, sin código.)
4. Al conectar y al reconectar pide `GET /api/notificaciones/` y, al reconectar, también refresca la copia local y avisa `reconexion` a la pantalla abierta, para recuperar lo perdido.
5. Cada aviso se reparte como evento `ilux:aviso` del navegador; cada pantalla escucha los suyos con `useAviso()` y vuelve a pedir su lista o detalle a la API. `catalogo.cambio` y `proyectos.cambio` refrescan la copia sin conexión; un aviso dirigido vuelve a pedir las notificaciones.
   - Varios avisos seguidos se agrupan (AUD-73): el primero recarga en el acto y los demás producen **una** recarga más, a los 2 s (listas y notificaciones) o a los 5 s (copia sin conexión). El último nunca se pierde: si llega un aviso mientras la copia se está bajando, se espera y se baja otra vez, porque la que venía pudo salir antes del cambio.
6. Ping cada 25 s para que los proxys no corten la conexión. Si en 10 s no llega nada (pong ni aviso), la conexión se da por muerta aunque el navegador la vea abierta (pasa al suspender el celular o cambiar de red) y se reconecta. Al volver a la pestaña o recuperar la red se comprueba en el acto (AUD-09). El servidor, en cada ping, revisa que la sesión siga viva (AUD-14).
   - La primera conexión después de perder y recuperar la red cuenta como reconexión (refresca copia y pantalla); solo se reinicia al cambiar de cuenta (AUD-10). Si la copia ya se está descargando, se reutiliza esa descarga.
   - Las notificaciones aplican solo la respuesta más reciente; marcar como leídas se ve en el acto y descarta las cargas que venían en camino; al cambiar de cuenta se vacían (AUD-12).
7. Cerrar sesión cierra solo el WebSocket de ese dispositivo (grupo `sesion_<clave>`); desactivar al usuario cierra todos los suyos.

### Si Valkey falla (AUD-07, auditoría 2)

- Los avisos son de mejor esfuerzo: salen después del commit (`transaction.on_commit(..., robust=True)`) y cada grupo se envía por separado. Si Valkey o la capa de canales fallan, la operación ya confirmada responde normal, el fallo queda en el log `scm.avisos` (consola) y los demás grupos sí reciben el aviso.
- Lo que no se pudo avisar en vivo se recupera: las notificaciones dirigidas quedaron guardadas en la misma transacción y el navegador las pide al reconectar, junto con la copia local y la pantalla abierta.
- Logout, desactivar y cambiar perfil tampoco fallan por Valkey: la sesión HTTP se borra igual, y el WebSocket huérfano se cierra con 4401 en su siguiente ping (cada 25 s), porque el servidor revisa en cada ping que la sesión siga viva (AUD-14). Lo mismo pasa cuando la sesión vence sola.
- No hace falta infraestructura nueva (outbox, reintentos en cola): la base de datos ya es la fuente de verdad (D22) y el cliente recupera al reconectar.
- La caché también usa Valkey (límite de peticiones y bloqueo por intentos). Antes, con Valkey caído **toda** la API respondía 500. Ahora (`config/cache_tolerante.py`) la API sigue funcionando y el fallo queda en el log `scm.cache`; mientras tanto no hay límite de peticiones ni bloqueo por intentos (Argon2 sigue haciendo lento cada intento). **Decisión a validar por el equipo**: se prefirió mantener el servicio a mantener esas dos protecciones durante la caída.

### Notificaciones guardadas (#66)

- Los avisos dirigidos (no los `*.cambio`) se guardan como `Notificacion` por destinatario activo, dentro de la misma transacción que el cambio: si se deshace, no queda nada. Así quien estaba sin señal o con la app cerrada las ve al volver.
- `GET /api/notificaciones/` → `{no_leidas, results}` con las últimas 50 propias (`?no_leidas=1` solo las pendientes); cada una trae `tipo`, `objeto_id`, `texto`, `numero` (SOL, si es de una solicitud), `creada`, `leida_en`.
- `GET /api/notificaciones/bandeja/?estado=no_leidas|leidas&page=N` (#55) → la paginación de siempre (`count`, `next`, `previous`, `results`, de a 50) más `no_leidas`; sin `estado` trae todas. Solo las propias, de la más nueva a la más vieja; otro `estado` responde 400 `validacion`. La usa la pantalla «Avisos» (`/avisos`, desde «Ver todos los avisos» en la campana; requiere conexión).
- `POST /api/notificaciones/leer/` con `{"ids": [...]}` o `{"todas": true}`; solo marca las propias. Marcar como leído no queda en la bitácora (#55: no cambia datos del negocio).
- Al reconectar, si llegaron avisos sin leer que la app no conocía, sale «Mientras no tenías señal llegaron N avisos» (#55). En la primera conexión no sale.
- `limpiar_sincronizacion` borra las leídas con más de 90 días.
- Grupos "por pantalla abierta" (criterio de #66, AUD-13): no se crearon porque hay un equivalente más simple y seguro. Cada evento ya va solo a quienes pueden ver la entidad (usuario, perfil o todos), solo lleva `{tipo, id}`, y cada pantalla abierta filtra lo suyo en el navegador con `useAviso()` y vuelve a pedir los datos a la API, que revisa permisos. Un grupo por pantalla obligaría al servidor a confiar en que el navegador diga qué pantalla tiene abierta y no aportaría privacidad (el aviso no trae datos). Propuesta: cambiar el criterio a "grupos por usuario, por perfil y por sesión; la pantalla abierta filtra los avisos en el navegador".
- Eventos de solicitudes hoy: `solicitud.enviada` (líder y director), `solicitud.devuelta` (solicitante), `solicitud.pendiente_autorizacion` (director), `solicitud.autorizada` (almacén), `solicitud.autorizada_solicitante` (solicitante, #174), `solicitud.cotizacion_aprobada` (solicitante, #55), `solicitud.cancelada` y `solicitud.cambio` (refresco). `solicitud.en_despacho` y `solicitud.remisionada` ya existen en la capa de servicios pero dependen de las remisiones (#40): hoy nada los dispara.
