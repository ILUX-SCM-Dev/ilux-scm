# 01 · Modelo de datos

Una sección por módulo de D23. Los diagramas usan Mermaid (GitHub los dibuja). Convenciones para todas las tablas:

- **Identificadores:** las tablas que se crean en el celular sin señal (solicitud, recepción, acciones de la cola) usan UUID generado en el cliente, para reenviar sin duplicar (D11). Las demás usan entero autoincremental.
- **Nada con historial se borra:** usuarios, elementos del catálogo, proyectos y clientes se desactivan o archivan (`activo`, `archivado`), porque los documentos viejos los referencian (D19, D21, D26). Las llaves foráneas a ellos son `PROTECT`. Lo creado por error que nada referencia se puede eliminar (D30, `auditoria.servicios.tiene_historial`).
- **Fechas** en UTC con zona; la pantalla las muestra en hora de Colombia.
- **Concurrencia:** las tablas que dos personas pueden editar a la vez (solicitud, remisión, configuración) llevan `version` (entero) para detectar choques (ver [04](04-api-y-eventos.md)).
- **Nada propio de ILUX** en el código: unidades, prefijos, formato y logo salen de `configuracion` (D20).
- **Bitácora:** cada cambio de los modelos marcados con ✎ escribe en `auditoria.Registro` desde la capa de servicios (D23).

## Cuentas (`cuentas`)

```mermaid
erDiagram
    User }o--|| Group : "perfil (uno)"
    User {
        int id PK
        string username UK
        string first_name
        string last_name
        bool is_active "se desactiva, no se borra"
        datetime last_login
    }
    Group {
        int id PK
        string name UK "OPERATIVO, ALMACEN, LIDER, DIRECTOR, ADMIN"
    }
    ImagenFirma {
        int id PK
        bytes png "PNG del trazo"
        string sha256 "huella del PNG"
        datetime creada_en
    }
```

- Se mantiene el `User` de Django (cambiar `AUTH_USER_MODEL` a mitad de proyecto es riesgoso). Cada usuario tiene **un** perfil, que es un grupo de Django (#19). El perfil Conductor no existe (D15).
- La imagen de cada firma vive en `auditoria.ImagenFirma` (#156, D25): tabla aparte en la base, nunca en el disco, y solo se agrega (modelo, QuerySet y trigger en PostgreSQL, como la bitácora). La enlazan `Autorizacion.imagen_firma` y `Recepcion.imagen_firma`; quién firmó, cuándo y desde dónde quedan en esas filas y en la bitácora.
- Las dos firmas guardan el nombre con que se firmó (AUD-52, #186): `Autorizacion.usuario_nombre` y `Recepcion.receptor_nombre`. Los documentos, el consolidado y las pantallas de detalle usan ese nombre aunque después se edite el usuario. Las firmas anteriores no lo tienen: sus documentos usan el de hoy y dicen «(nombre actual)». Las listas y los filtros usan el nombre de hoy, y quien despachó, anuló o marcó la aprobación del cliente también (son hechos del estado, no firmas; el nombre de ese momento está en la bitácora).
- Cédula opcional en `Ficha.cedula` (D31, reemplaza Q7): única si se escribe, solo la ve quien gestiona usuarios, enmascarada en la bitácora. Sin teléfono. Desde el #46 recibe el usuario con sesión (`Recepcion.receptor`, D16). `Empleado` y las tablas del prototipo (`RemisionPrototipo`, `ItemRemisionPrototipo`, su `Firma` y `Devolucion`) ya no se usan ni se llenan; se conservan solo porque el código de Herramientas (fase 2) las lee. Se borran cuando la fase 2 se rehaga sobre la remisión nueva.

## Configuración (`configuracion`)

```mermaid
erDiagram
    Empresa ||--o{ Unidad : "define"
    Empresa ||--o{ Consecutivo : "lleva"
    Empresa {
        int id PK "una sola fila"
        string nombre
        string nit
        string direccion
        string telefono
        bytes logo "PNG o SVG"
        string color_principal
        string formato_remision_codigo "OP-I-F-01"
        string formato_remision_version "03"
        date formato_remision_vigencia
        string formato_recepcion_codigo "soporte de recepción (#51)"
        string formato_recepcion_version
        date formato_recepcion_vigencia
        string prefijo_solicitud "SOL"
        int digitos_remision "4"
        bool aprobacion_cliente_con_cotizacion
        bool remision_manual
        int sesion_horas "12"
        int version
    }
    Unidad {
        int id PK
        string codigo UK "MT, KG, UND"
        string nombre
        bool admite_decimales
        bool activa
    }
    Consecutivo {
        int id PK
        string tipo "SOLICITUD o REMISION"
        int anio "0 para remisión o serie sin año"
        int ultimo
    }
```

- `Consecutivo` se toma con `SELECT … FOR UPDATE` dentro de la transacción que asigna el número; nunca se reutiliza un número (D7). Única por (`tipo`, `anio`).
- El número inicial lo fija solo el administrador y solo hacia adelante (D7, D9).
- Las unidades dejan de ser `TextChoices` en el código (D13, D20); la migración crea las que hoy existen.

## Catálogo (`catalogo`)

```mermaid
erDiagram
    Grupo ||--o{ Elemento : "agrupa"
    Unidad ||--o{ Elemento : "se mide en"
    Elemento {
        int id PK
        string codigo UK "texto: 609009-1, H00001002"
        string nombre "índice para el buscador"
        int grupo FK
        int unidad FK
        string tipo "MATERIAL, HERRAMIENTA, EQUIPO_SEGURIDAD"
        bool activo
    }
    Grupo {
        int id PK
        string nombre UK
    }
```

- Es el `Material` actual con la unidad como llave a `Unidad`; se renombra a `Elemento` en el mismo issue que la cambia (#67) o se deja el nombre, como decida quien lo programe.
- Lo editan la líder y el administrador, sin aprobación (D17, P6). ✎

## Proyectos y clientes (`proyectos`)

```mermaid
erDiagram
    Cliente ||--o{ Proyecto : "tiene"
    Cliente {
        int id PK
        string nombre UK
        string nit "opcional"
        bool archivado
        int version
    }
    Proyecto {
        int id PK
        string nombre
        string codigo "opcional, único si se escribe"
        int cliente FK
        bool archivado
        int creado_por FK
        datetime creado_en
        int version
    }
```

- Los crean la líder y el administrador (D21, P9); los demás eligen de una lista con búsqueda. Un proyecto con historial se archiva. ✎
- Único por (`cliente`, `nombre`) sin importar mayúsculas; el número del proyecto y el nombre del cliente también. El cliente se llena solo al elegir el proyecto.
- Crear o reactivar un proyecto bloquea la fila de su cliente: archivar el cliente al mismo tiempo no deja un cliente archivado con proyectos activos.
- Un cliente con proyectos activos no se archiva; con el cliente archivado no se crean ni reactivan proyectos suyos.
- Los proyectos del prototipo (`remisiones.Proyecto`) pasaron a esta app con el mismo id y el cliente "Sin cliente asignado", que la líder corrige en el panel (#65).

## Solicitudes (`solicitudes`)

```mermaid
erDiagram
    Solicitud ||--o{ ElementoSolicitud : "pide"
    Solicitud ||--o{ ActividadSolicitud : "describe"
    Solicitud ||--o{ Autorizacion : "recibe"
    Solicitud ||--o| AprobacionCliente : "con Cotización"
    Solicitud ||--o{ Devolucion : "devuelta con comentario"
    Proyecto ||--o{ Solicitud : ""
    Material ||--o{ ElementoSolicitud : ""
    Solicitud {
        uuid id PK "creado en el celular"
        string numero UK "SOL-2027-0001, null en borrador"
        int proyecto FK "puede faltar en borrador"
        int cliente FK "copia al enviar"
        int solicitante FK
        date fecha_requerida
        bigint numero_servicio "P10"
        string numero_cotizacion_interna
        bool tipo_material
        bool tipo_herramientas
        bool tipo_equipo_seguridad
        bool tipo_cotizacion
        text observaciones
        int tecnicos
        int auxiliares
        decimal horas
        int dias
        string horario "DIURNO o NOCTURNO"
        bool vehiculo_empresa
        bool viaticos
        string estado
        text motivo_cancelacion
        json original "lo pedido al primer envío (§7.2)"
        datetime creada_en
        datetime enviada_en
        int version
    }
    ElementoSolicitud {
        int id PK
        uuid solicitud FK
        int material FK
        decimal cantidad
        string observacion
        int orden
    }
    ActividadSolicitud {
        int id PK
        uuid solicitud FK
        int orden
        text descripcion
    }
    Autorizacion {
        int id PK
        uuid solicitud FK
        string tipo "LIDER o DIRECTOR"
        int usuario FK
        string usuario_nombre "con el que firmó (AUD-52)"
        int imagen_firma FK "ImagenFirma; solo la ven LIDER, DIRECTOR y ADMIN (D1)"
        string sha256 "huella de la imagen, también en la bitácora"
        datetime fecha
    }
    AprobacionCliente {
        int id PK
        uuid solicitud FK
        int marcada_por FK
        datetime fecha
        text nota
    }
    Devolucion {
        int id PK
        uuid solicitud FK
        int por FK
        text comentario
        datetime fecha
    }
```

- El número se asigna al **enviar** con señal; antes se muestra "Provisional" (D11).
- Al enviar se copia el cliente del proyecto: si después el proyecto cambia de cliente, la solicitud no cambia.
- Cantidades: `decimal(12,2)`; si la unidad no admite decimales, la capa de servicios exige entero (regla que ya existe en el prototipo).
- La líder puede modificar elementos durante la revisión (§6.6): cada cambio va a la bitácora con valor anterior y nuevo. ✎
- Implementado en #27 (`solicitudes/servicios.py`). Un borrador se guarda incompleto; al enviar se exige proyecto activo, fecha requerida y al menos un elemento con material activo.
- `Devolucion` aquí es "devuelta para corrección", no devolución de herramientas (§9, fuera de V1).

## Remisiones (`remisiones`)

```mermaid
erDiagram
    Solicitud ||--o{ Remision : "una o varias (D5, D14)"
    Remision ||--|{ VersionRemision : "D7"
    VersionRemision ||--|{ ElementoRemision : "lleva"
    Elemento ||--o{ ElementoRemision : ""
    Remision {
        int id PK
        int numero UK "4 dígitos, al generar"
        uuid solicitud FK
        int proyecto FK "heredado"
        int cliente FK "heredado"
        string estado
        bool es_ultima "cierra la solicitud"
        string conductor "texto libre (D15)"
        int version_vigente "número de versión"
        string token_qr "identificador firmado"
        int creada_por FK
        datetime generada_en
        int generada_por FK
        datetime despachada_en
        int despachada_por FK
        text motivo_pendiente_entrega
        text motivo_anulacion
        int version
    }
    VersionRemision {
        int id PK
        int remision FK
        int numero "1, 2, 3"
        bool vigente "una sola por remisión"
        text motivo "obligatorio desde la 2"
        json contenido "foto comercial al generar"
        string contenido_sha256
        bytes pdf_oficial "D25, #45"
        string pdf_sha256
        int creada_por FK
        datetime creada_en
    }
    ElementoRemision {
        int id PK
        int version FK
        int elemento FK
        decimal enviado "columna E"
        decimal pendiente "columna P, foto al generar"
        string observacion
    }
```

- En **preparación** almacén edita la versión 1 libremente (D5); la solicitud original no se toca (§7.2). Puede agregar elementos que no estaban en la solicitud (P3).
- Al **generar** se asignan número y PDF. Desde ahí, cambiar algo crea una versión nueva con motivo; la anterior y su PDF quedan intactos y se avisa al receptor (D7).
- `pendiente` = lo pedido en la solicitud menos lo enviado en todas las remisiones generadas hasta esa, calculado una vez al generar (el documento oficial no cambia aunque luego haya otra remisión).
- **Versión vigente (AUD-41):** cada remisión tiene exactamente una versión con `vigente = true` (restricción única parcial). Es la única que suma al saldo y a los conteos. Una versión nueva (#44) apaga la anterior, que se conserva tal cual (elementos, columna P, foto y, cuando exista, su firma de recepción).
- **Foto comercial (AUD-36):** al generar se guarda en la versión `contenido` (número, solicitud, proyecto y cliente heredados, y cada elemento con código, nombre, unidad del catálogo de ese momento y si esa unidad admitía decimales, enviado y pendiente) y su huella `contenido_sha256`, que también va a la bitácora. La pantalla y los documentos (#45) de una remisión generada salen de ahí, aunque después cambien el catálogo o el proyecto. Las remisiones generadas antes de la foto no la tienen: se muestran con los datos actuales y la API lo dice (`origen = "actual"`); no se inventa el pasado. El despacho (conductor) y la recepción son hechos posteriores y se guardan aparte.
- **Decimales de la recepción (AUD-50, #184):** la cantidad recibida se valida con la unidad de la versión que se firma, con señal y desde la cola. `admite_decimales` está en la foto desde el #184. Una versión emitida antes no lo tiene: se consulta la unidad que dice su foto en la configuración de hoy; una sin foto usa el catálogo de hoy. Las fotos anteriores no se modifican.
- **PDF oficial (#45, D25):** al generar o modificar se arma el PDF de esa versión desde su foto y se guarda en `pdf_oficial` con su huella; nunca se sobrescribe. El PDF de consulta (con lo que pasó después) se arma cuando se pide y no se guarda. Tabla del formato OP-I-F-01: Cant (lo pedido) · Und · Material · E · R · P · D, sin valores.
- La columna D (devolución) queda vacía en V1 (D10).
- Sugerencias de conductor: `DISTINCT conductor` de remisiones recientes, sin tabla aparte (D15).

### Qué queda del prototipo (AUD-53, #187)

El prototipo se **retiró de la aplicación** en el #46. Lo que sigue en el código es para rehacer Herramientas en la fase 2; nadie lo llena y ninguna pantalla lo usa.

| Qué | Estado |
|---|---|
| `/api/remisiones/…`, `/api/empleados/`, `/api/verificar/`; el escaneo y la firma en el celular de almacén; los receptores en el paquete del celular | Retirado: la API responde 404 |
| Tablas `Empleado`, `RemisionPrototipo`, `ItemRemisionPrototipo`, `Firma` y `Devolucion` (de `remisiones`, no la de `solicitudes`) | Se conservan con lo que tuvieran. La aplicación no crea filas, salvo `Devolucion` por su ruta |
| `/api/resumen/` | Activa, sin pantalla. Pide `reportes.ver` (todos menos Operativo). Cuenta solo remisiones del prototipo |
| `/api/herramientas/pendientes/` y su Excel | Activas, sin pantalla. Piden `remision.ver_todas` (todos menos Operativo) |
| `/api/items/<id>/devolver/` | Activa, sin pantalla. Pide `herramientas.devolver` (Almacén). Queda en la bitácora |
| `paginas/Panel.jsx`, `paginas/Herramientas.jsx`, `services/excel.py::excel_herramientas` | Código sin ruta en la aplicación |
| `/admin` de Django | Solo el superusuario del equipo. `Empleado`, `Firma` y `Devolucion` del prototipo se pueden editar ahí |

No interfiere con la V1: la remisión nueva no lee esas tablas. Solo comparten la **serie de números** (D9), para que una remisión nueva no repita el número de una vieja. Borrarlas es deuda de la fase 2 y pide respaldo previo: `Empleado` y `Firma` pueden tener cédulas.

## Recepción (`recepcion`)

```mermaid
erDiagram
    Remision ||--o| Recepcion : "una sola (P2)"
    Recepcion ||--|{ RecepcionElemento : "elemento por elemento"
    ElementoRemision ||--o| RecepcionElemento : ""
    ImagenFirma ||--o| Recepcion : ""
    Recepcion {
        uuid id PK "creado en el celular"
        int remision FK "UNIQUE: gana la primera"
        int version_recibida "versión escaneada"
        int receptor FK "quien escanea con sesión"
        string receptor_nombre "con el que firmó (AUD-52)"
        int imagen_firma FK "ImagenFirma (#156)"
        datetime firmada_en_dispositivo
        datetime recibida_en "llegada al servidor"
        bool con_novedades
        bytes pdf_oficial "soporte de recepción (#51)"
        string pdf_sha256
    }
    RecepcionElemento {
        int id PK
        uuid recepcion FK
        int elemento_remision FK
        string resultado "RECIBIDO o NOVEDAD"
        decimal recibido "columna R (P7)"
        text novedad
    }
```

- `UNIQUE(remision)` hace cumplir P2 en la base: la primera firma que llega gana; la segunda recibe 409 "ya recibida por …".
- Una recepción firmada no se modifica; las correcciones van por D7 (versión nueva de la remisión, la recepción queda como estaba).
- Si la recepción llega sobre una versión vieja (se modificó mientras el receptor estaba sin señal), se acepta, queda marcada y se avisa a almacén (ver [05](05-sin-conexion.md)).

## Notificaciones, auditoría, reportes y sincronización

```mermaid
erDiagram
    User ||--o{ Notificacion : "recibe"
    User ||--o{ Registro : "hace"
    User ||--o{ AccionSincronizada : "envía"
    Notificacion {
        bigint id PK
        int destinatario FK
        string tipo "solicitud.enviada, etc."
        string objeto_id
        datetime creada_en
        datetime leida_en
    }
    Registro {
        bigint id PK
        datetime fecha
        int usuario FK "null si es el sistema"
        string accion "crear, modificar, firmar, ..."
        string modelo "solicitudes.Solicitud"
        string objeto_id
        json cambios "campo: [antes, despues]"
        string ip
    }
    DocumentoPDF {
        bigint id PK
        string tipo "SOLICITUD, REMISION, RECEPCION"
        string objeto_id
        int version
        bytes contenido
        string sha256
        int generado_por FK
        datetime generado_en
    }
    AccionSincronizada {
        uuid id PK "lo genera el celular"
        int usuario FK
        string tipo
        datetime recibida_en
        int status_http
        json respuesta
    }
```

- **Notificacion** (`notificaciones`, #66): una fila por destinatario. Es lo que lee la bandeja (#55) y lo que se pide al reconectar ("lo que me perdí desde X").
- **Registro** (`auditoria`, #21): solo se inserta. El modelo rechaza `save()` sobre una fila existente y `delete()`; en producción, además, el usuario de la base de la app no tiene permiso de `UPDATE` ni `DELETE` sobre esa tabla (D26).
- **DocumentoPDF** (`reportes`): PDF oficiales versionados, nunca sobrescritos (D25). Único por (`tipo`, `objeto_id`, `version`). Se lee y escribe por una capa de almacenamiento (`reportes.almacen`) para poder llevarlos a otro servicio sin tocar el resto (Q10).
- **AccionSincronizada** (`sincronizacion`, #25): guarda la respuesta de cada acción de la cola; si el celular reenvía el mismo UUID, el servidor devuelve la misma respuesta sin repetir la acción. Se limpia a los 30 días.

## Índices que se necesitan desde el principio

- `Solicitud(estado, enviada_en)`, `Solicitud(solicitante, creada_en)`, `Solicitud(numero)`.
- `Remision(estado)`, `Remision(solicitud)`, `Remision(numero)`.
- `Elemento(nombre)` con `pg_trgm` para el buscador por partes del nombre (#29).
- `Notificacion(destinatario, leida_en)`, `Registro(modelo, objeto_id)`, `Registro(fecha)`.
