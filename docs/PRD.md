# PRD — SCM (Sistema de Control de Materiales y Remisiones Digitales)

Versión 1.2 del PRD · 24 dic 2026 (estado verificado contra `main`, #204). Producto configurable; **ILUX Ingeniería S.A.S. es el primer cliente** (D20).

Este documento es el **punto de entrada**: resume qué se construye, qué no y en qué estado está. No repite el detalle; lo enlaza. Si algo aquí choca con una fuente más específica, **manda la fuente**:

| Orden | Fuente | Qué manda |
|---|---|---|
| 1 | [`decisiones.md`](decisiones.md) (D1–D33, P1–P12) | Lo que ILUX aprobó y lo que el equipo decidió. Cambiar una regla lo aprueba ILUX antes de programarla |
| 2 | [`requerimientos-v1.md`](requerimientos-v1.md) | Alcance funcional por módulo (resumen del documento maestro de ILUX) |
| 3 | [`diseno/`](diseno/README.md) | Modelo de datos, estados, permisos, API y eventos, sin conexión, dónde vive cada dato |
| 4 | [`adr/`](adr/README.md) | Decisiones de arquitectura |
| 5 | Este PRD | Resumen y estado |

**Regla para quien programa (persona o IA):** si algo no está en estas fuentes, se pregunta; no se inventa.

---

## 1. Qué es y para quién

Aplicación web instalable (PWA) que cubre el recorrido de un material desde que se pide en obra hasta que se recibe con firma:

1. El **operativo o ingeniero** crea la solicitud desde el celular, incluso sin señal.
2. La **líder de servicios** la revisa, la devuelve o la aprueba, y firma (o firma el **director operativo**).
3. **Almacén** arma el despacho sin tocar la solicitud original y genera una o varias **remisiones** con QR (parciales, en días distintos, también manuales).
4. Almacén **despacha** con el nombre del conductor.
5. Quien escanea el QR en obra **confirma elemento por elemento y firma** la recepción.

Problema que resuelve: remisiones en papel (formato OP-I-F-01), sin trazabilidad, sin avisos y sin firma verificable.

Métricas de éxito (de ILUX): una solicitud se encuentra buscando su número; cada remisión tiene dueño de la firma y de la recepción; la empresa opera y configura el sistema **sin el equipo** (D19).

## 2. Alcance de la V1

**Dentro:**
- Solicitudes con borrador, envío, revisión, devolución, aprobación del cliente (solo con la casilla Cotización), firmas y cancelación con motivo.
- Almacén: bandeja, preparación del despacho, remisiones (incluidas las manuales y las parciales), cierre del despacho, despacho con conductor, modificación con versión nueva, anulación y «Pendiente de entrega».
- Recepción con QR firmado, novedades con cantidad real y firma; funciona sin señal en lo operativo (D11).
- PDF de solicitud, de remisión (formato OP-I-F-01) y soporte de recepción; Excel individual y consolidado.
- Avisos en vivo (WebSockets), notificaciones guardadas, bitácora solo-agregar.
- Tablero de consulta para el director operativo: lo que espera su firma, lo que se vence, lo atascado, lo que va en camino y lo que llegó mal (D32).
- Autogestión: usuarios, proyectos y clientes, catálogo con importador, configuración de la empresa, consecutivos, exportación completa.
- Producción en DigitalOcean con respaldos, prueba de carga y revisión de seguridad.

**Fuera de la V1 (confirmado por ILUX o por el documento maestro):**
- Inventario, existencias, saldos y stock. **El SCM es independiente de SAG y no maneja inventarios.**
- Precios, valores en pesos, pagos. Sin «valor de cotización» ni «valor de viáticos».
- Devolución de herramientas (segunda fase, con SAG).
- Indicadores por persona. Del resto de la gestión, la V1 trae solo el tablero de la directora (D32).
- Avisos por correo.
- Acceso del conductor (es un texto en la remisión; D15).
- Multiempresa: una instalación por cliente (D20).
- Segundo factor de autenticación y cierre por inactividad (quitados el 14 dic, D26).
- DigitalOcean Spaces (D25).

## 3. Perfiles

Cinco perfiles; matriz completa en [`diseno/03-permisos.md`](diseno/03-permisos.md). Un solo grupo por usuario.

| Perfil | Qué hace | Límites importantes |
|---|---|---|
| **OPE** Operativo / Ingeniería (un solo perfil, D1) | Crea y envía solicitudes, ve las suyas, **recibe y firma** al escanear un QR (D16) | No ve solicitudes ajenas; para otra, la busca por número y solo la ve si tiene permiso |
| **ALM** Almacén | Ve autorizadas, prepara, genera, despacha, modifica (D7), anula, marca «Pendiente de entrega» | No firma autorizaciones ni recepciones |
| **LID** Líder de servicios | Revisa, modifica, devuelve, aprueba, marca aprobación del cliente, firma; gestiona usuarios (salvo LID y ADM), proyectos, clientes y catálogo | No cambia la configuración de la empresa |
| **DIR** Director operativo (Diana, D3) | Firma autorizaciones (con la de la líder basta, D2); ve bitácora | No crea ni revisa solicitudes |
| **ADM** Administrador | Configuración de la empresa, exportación completa, anulación, gestión total de usuarios | No firma autorizaciones (Q6, por confirmar con ILUX) |

El conductor no tiene usuario ni lista: su nombre se escribe en la remisión (D15, P5).

## 4. Numeración

- **Solicitud:** `SOL-AAAA-NNNN` (prefijo configurable; reinicia por año por defecto). Se asigna al enviar por primera vez. Un borrador sin enviar no tiene número, y al reenviar una devuelta **conserva el mismo número**.
- **Remisión:** cuatro dígitos, independiente de la solicitud, sin duplicados. Arranca en el número en que vaya ILUX el día del lanzamiento (el formato manual del 1 dic ya iba en 5121; D9). Número inicial y prefijos se fijan en la configuración de la empresa y **solo se pueden mover hacia adelante** (D7).
- **Números no se reutilizan:** una solicitud cancelada o una remisión anulada conservan el suyo (D7).
- **Número de servicio:** dato que escribe quien solicita (entero, separador de miles, en rojo). **Pendiente P10:** qué es y si pertenece al proyecto o a cada solicitud.
- Los consecutivos salen de `configuracion.Consecutivo` con `select_for_update`, dentro de la misma transacción que crea el documento.

## 5. Estados

Cambios de estado **solo en la capa de servicios** (D23); cada uno revisa perfil, estado y `version`, escribe bitácora y publica su aviso después del commit. Diagramas y tabla completa de quién/condición/aviso: [`diseno/02-estados.md`](diseno/02-estados.md).

**Solicitud:** En elaboración → En revisión → (Devuelta ⇄ En revisión) → [Pendiente de aprobación del cliente, solo con Cotización] → Pendiente de autorización → **Autorizada** → En proceso de despacho → **Remisionada completamente**; **Cancelada** (con motivo) desde cualquier estado previo a «En proceso de despacho».

**Remisión:** En preparación → **Generada** (número, QR y PDF) → **Despachada** → **Recibida** / **Recibida con novedades**; **Pendiente de entrega** (despachada que no llegó, con motivo, D29) y **Anulada** (con motivo, D7). Una preparación sin generar se descarta y no deja número.

## 6. Reglas de negocio que no se rompen

| # | Regla | Fuente |
|---|---|---|
| RN1 | Toda solicitud lleva la firma de la líder o de Diana antes de llegar a almacén. La aprobación del cliente solo existe con la casilla Cotización | D2 |
| RN2 | Lo que se firma se guarda como foto (contenido, huella SHA-256 y versión vista); una acción sobre una versión vieja da 409 | AUD-15/16 |
| RN3 | Almacén prepara el despacho sin modificar la solicitud original; puede editar hasta el final y marcar la última remisión | D5 |
| RN4 | Una remisión siempre pertenece a una solicitud (también la manual, en otro día) y hereda proyecto y cliente | D14, D21 |
| RN5 | La remisión se versiona al modificarla, con motivo; la anterior y su firma quedan intactas; se avisa al receptor | D7 |
| RN6 | La remisión no se asigna a nadie: recibe quien escanea el QR con su sesión; si dos escanean, gana la primera firma que llega al servidor | D16 |
| RN7 | Se puede firmar siempre, aun con novedades; la recepción firmada no se modifica. En «Recibido con novedad» se registra la cantidad real | D10, P7 |
| RN8 | La firma de recepción corresponde a la versión que se vio; en una versión nueva sin firma el documento lo dice y remite a la versión firmada | D7, AUD-47 |
| RN9 | El PDF oficial sale de la foto de la versión generada, no del catálogo de hoy; se guarda versionado y nunca se sobrescribe | D25, AUD-36 |
| RN10 | Acciones idempotentes (`Idempotency-Key`) que no se duplican al reintentar sin señal; un rechazo queda registrado y no bloquea la cola | #25 |
| RN11 | Las acciones concurrentes se serializan con bloqueo de filas; dos personas no producen dos números ni dos firmas | D22, AUD |
| RN12 | Bitácora solo-agregar: quién creó, modificó (antes y después), aprobó, firmó, generó, despachó y recibió; nadie la edita ni la borra desde la app | D26 |
| RN13 | Nada propio de ILUX en el código (nombre, logo, colores, prefijos, formato del documento, unidades): todo sale de la configuración | D20 |
| RN14 | Se pueden eliminar solo usuarios, proyectos y clientes creados por error y nunca usados; si algo los referencia, se desactivan o archivan | D30 |

RN8 se cumple desde el #157: si la versión que se muestra no es la firmada, la pantalla, el PDF y el Excel no muestran la firma, dicen qué versión se firmó y remiten al soporte de recepción (#51), que sí la tiene.

## 7. Datos

Modelo completo: [`diseno/01-modelo-de-datos.md`](diseno/01-modelo-de-datos.md). Por módulo Django:

| Módulo | Entidades principales |
|---|---|
| `cuentas` | Usuario, perfil (grupo), `Ficha` (cédula opcional, cambio de clave obligatorio) |
| `configuracion` | `Empresa` (nombre, logo, color, formato OP, prefijos, opciones del flujo), `Unidad`, `Consecutivo` |
| `catalogo` | `Material` (material, herramienta, equipo de seguridad) con código, nombre, unidad, tipo y `Grupo` |
| `proyectos` | Cliente, Proyecto (archivables) |
| `solicitudes` | Solicitud, elementos, datos operativos, `Autorizacion` (firma y foto), historial |
| `remisiones` | Remisión, `VersionRemision` (foto del contenido, huella, vigente y PDF oficial), elementos, conductor. La lógica del despacho está en `remisiones/despacho.py`. Conserva las tablas del prototipo (ver deuda en §10) |
| `recepcion` | `Recepcion` (ligada a la versión firmada), receptor, elementos con novedad y cantidad real, firma |
| `notificaciones` | Avisos guardados (`/api/notificaciones/`) y canal en vivo (`/ws/avisos/`) |
| `auditoria` | `Registro` (bitácora solo-agregar con trigger) |
| `sincronizacion` | `AccionSincronizada` (idempotencia) y paquete de descarga al celular |
| `reportes` | Exportación completa (#67) y Excel consolidado con filtros (#53) |

Dónde vive cada dato y por cuánto tiempo: [`diseno/06-donde-vive-cada-dato.md`](diseno/06-donde-vive-cada-dato.md). **Meta (D25): todo en PostgreSQL**, firmas y PDF oficiales incluidos, sin servicio externo de archivos en V1. Estado en `main`: el PDF oficial de cada versión de remisión está en `VersionRemision.pdf_oficial` y las firmas de autorización y de recepción en `auditoria.ImagenFirma` (#156). Solo las tablas del prototipo siguen usando el disco.

## 8. Requisitos no funcionales

- **Capacidad:** unos 30 usuarios; meta de 30 a 50 simultáneos, comprobada con prueba de carga antes de producción (D18). 200 o más solicitudes y remisiones al mes (P8).
- **Sin conexión (D11, ADR 0006):** operativo, no total. Sin señal se puede consultar lo descargado, crear y editar solicitudes en cola, escanear QR de remisiones guardadas, confirmar elementos, registrar novedades y firmar. Requieren conexión: autorizaciones, administración y despacho. La copia local se borra al cerrar sesión.
- **Tiempo real (D22):** el WebSocket solo avisa; la API es la fuente de verdad; el aviso queda guardado para quien estaba sin señal.
- **Seguridad (D26):** cookie de sesión HttpOnly + CSRF, Argon2, bloqueo por intentos, límites de peticiones, HTTPS/WSS con HSTS, base sin acceso público y usuario de base sin privilegios de borrado en la bitácora, `check --deploy` en el CI, auditoría de dependencias.
- **Autogestión (D19):** prioridad número uno. El `/admin` de Django queda solo para el equipo.
- **Documentos:** PDF sobre OP-I-F-01 v03 (columnas E, R, P, D; sin valores) y QR con identificador firmado. Cada hoja lleva arriba el título del documento y el código del formato, y abajo los datos de la empresa, la fecha de generación, de qué documento es (número y, en la remisión, versión) y «Página N». No se imprime el total de páginas.
- **Idioma:** interfaz y código en español de Colombia; textos orientados a la persona, no al sistema.
- **Accesibilidad móvil:** sin desborde a 360 px; campana de avisos dentro de la pantalla.

## 9. Arquitectura y stack

Monolito modular (D23, ADR 0001), una instalación por cliente (ADR 0004):

- Backend: Django 6 + DRF, ASGI (Uvicorn/Daphne), Channels; PostgreSQL 17; Valkey 8 (caché, bloqueo de intentos, avisos). Python 3.12.
- Frontend: React 18 + Vite 8, PWA (vite-plugin-pwa), IndexedDB (`idb`), react-router-dom 7. Node 22, npm, JavaScript.
- Documentos: ReportLab (PDF), openpyxl (Excel).
- Producción: una imagen Docker en DigitalOcean App Platform con PostgreSQL y Valkey gestionados, red privada, región Nueva York (D24). Se monta al final (Etapa 6); la imagen se prueba antes en local.
- CI: ruff, Prettier, ESLint, `makemigrations --check`, pip-audit, npm audit, `check --deploy`, pruebas con PostgreSQL y Valkey reales, job de Docker.

## 10. Plan y estado (24 dic 2026)

| Etapa | Contenido | Estado |
|---|---|---|
| 0–1 | Alineación y fundaciones: sesión segura, bitácora, perfiles, configuración, consecutivos, usuarios, sin conexión, importador de catálogo | Hecho |
| 2 → Demo α | Solicitud completa, avisos, panel de la líder, revisión, firmas, cancelar, PDF y Excel | Hecho |
| 3 | Almacén, remisiones, parciales, despacho, modificar, anular, PDF OP-I-F-01 | Hecho |
| 4 → Demo β | Recepción con QR, novedades, firma, soporte de recepción en PDF y Excel | Hecho |
| 5 | Excel consolidado, historial, bitácora con filtros, centro de avisos, búsqueda y filtros, exportación completa ([criterios](criterios/)) | Hecho |
| 6 | Producción | **Listo en local, falta lo que depende de ILUX** (abajo) |

**Etapa 6, qué hay y qué falta:**

| Tema | Hecho y probado en local | Falta |
|---|---|---|
| Despliegue (#9) | Imagen, `.do/app.yaml`, usuarios de base separados y [guía](operacion/despliegue.md) | Cuenta de ILUX (P11), dominio (P12) y comprobarlo allá |
| Respaldos (#58) | Guiones cifrados y simulacro completo ([guía](operacion/respaldos.md)) | Destino externo, quién guarda la clave y repetirlo allá |
| Carga (#68) | Prueba con 30 y 50 usuarios, sin errores. Con todos a la vez no se cumple la meta de 500 ms ([resultados](operacion/carga.md)) | Repetirla en DigitalOcean |
| Seguridad (#2, #68) | Lista de D26 y ZAP, sin hallazgos altos ([resultados](operacion/seguridad.md)) | Repetir ZAP allá y repositorio privado (T1) |
| Datos (#5) | Importador, vista previa y [guía de carga inicial](operacion/carga-inicial.md) | Catálogo, personas y proyectos de ILUX |
| Manuales (#12) | Uno por perfil y el técnico ([manuales](manuales/README.md)) | Videos y capacitación |
| Aceptación (#4) y entrega (#69) | [Casos](aceptacion/casos.md), [guion de la demo](aceptacion/demo.md) y [plantilla del acta](entrega/acta.md) | Que ILUX pruebe, haga el piloto y firme |

Auditorías mezcladas en `main`: 1 a 4 (AUD-01 a AUD-44). De la 5 solo quedó la lista de temas: lo que se pudo comprobar se corrigió por separado, y lo que no tiene definición no se reconstruyó de memoria. Los hallazgos posteriores tienen su issue. El resumen está en el [informe de cierre](entrega/informe-cierre-v1.md).

Plazo (D28): dos meses de implementación, tentativamente enero y febrero de 2027, contados desde la formalización y la información inicial; objetivo interno de 40 días.

Deuda anotada: retirar las tablas y las rutas del prototipo al diseñar la fase 2, con respaldo previo (#209; qué queda y por qué, en [`diseno/01`](diseno/01-modelo-de-datos.md#qué-queda-del-prototipo-aud-53-187)); medir el tamaño real de las firmas en la base (Q10).

## 11. Pendientes

**Con ILUX:** todo está en [`entrega/pendientes-ilux.md`](entrega/pendientes-ilux.md), escrito para quien no es técnico, con lo que hace hoy el sistema y una recomendación: P10, P11, P12, AUD-37, AUD-40, AUD-49, #44, Q6, la cédula (D31), la Ley 1581, el catálogo, la copia externa y las fechas.

**Del equipo:** T1 repo privado antes de producción; T2 nombre del producto (no «ILUX»); T3 facturación; T4 contrato corto.

## 12. Cómo se trabaja y cómo se agrega una función

- Flujo y definición de terminado: [`flujo-de-trabajo.md`](flujo-de-trabajo.md) y `CLAUDE.md`.
- Una función nueva se pide con el **prompt de corte** (objetivo, perfiles, alcance con lo que entra y no entra, decisiones que aplican, criterios Given/When/Then, preguntas abiertas) y siempre empieza por el plan.
- Si una función nueva cambia una regla de este PRD, **primero se actualiza este documento y `decisiones.md`, y la aprueba ILUX**; después se programa.
