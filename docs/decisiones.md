# Decisiones del proyecto — V1 (estado al 16 dic 2026)

Registro único de decisiones del SCM. Fuentes: documento maestro de requerimientos de ILUX (v1.0, nov 2026) con sus notas a mano; reuniones con ILUX del 1 y del 10 dic 2026; reunión con el experto en software a la medida del 11 dic; propuesta enviada a ILUX el 13 dic.

Reglas:
- Cualquier cambio a una regla del proceso lo aprueba ILUX antes de programarlo (§19 del documento).
- Una decisión reemplazada no se borra: se marca y se apunta a la que la reemplaza.
- Los issues citan estas decisiones por número (por ejemplo `[D16]`).
- Nada comercial (precios, pagos) va en este repositorio mientras sea público.

Estados: **Vigente** · **Cerrada** (pregunta resuelta) · **Reemplazada** · **Modificada** · **Propuesta** (falta respuesta de ILUX).

## Decisiones

| # | Tema | Decisión | Estado | Fecha |
|---|---|---|---|---|
| D1 | Notas a mano | Operativo e Ingeniería son un solo perfil. Se eliminan "valor de cotización" y "valor de viáticos". Tipo de solicitud con 4 casillas (Material, Herramientas, Equipo de seguridad, Cotización). Las firmas solo aparecen en la vista de la líder y del director. Las listas no muestran todo: una solicitud se encuentra buscando su número. El panel de la líder filtra por estado. Devolución de herramientas fuera de V1. (La parte del conductor la reemplaza D15.) | Vigente | 1 dic |
| D2 | Firma antes de almacén | Toda solicitud necesita la firma de la líder de servicios o de Diana antes de llegar a almacén; con la de la líder basta. Con la casilla Cotización, además, la aprobación del cliente. La mayoría no lleva cotización. | Cerrada | 10 dic |
| D3 | Director operativo | Perfil propio; lo tiene Diana. | Vigente | 1 dic |
| D4 | Proyecto y cliente como texto libre | Reemplazada por D21. | Reemplazada | 11 dic |
| D5 | Cierre del despacho | Almacén puede editar el despacho hasta el final. Al generar una remisión marca si es la última y la solicitud pasa a "Remisionada completamente". | Vigente | 1 dic |
| D6 | Recibe el usuario asignado | Reemplazada por D16: ya no hay asignación ni reasignación. | Reemplazada | 10 dic |
| D7 | Cuando algo sale mal | Remisión con error: el técnico registra la novedad al recibir. Si no lo hizo, almacén puede modificar la remisión después de generada, con salvaguardas: motivo obligatorio, versión nueva, la original y su firma de recepción quedan intactas, aviso al receptor y PDF con la versión. Solicitud cancelada: estado con motivo; el número no se reutiliza. Número inicial del consecutivo: solo el administrador, solo hacia adelante, y queda en la bitácora. Estado por siniestro o no entrega: ver P4. | Vigente | 1 dic |
| D8 | Borradores | Una solicitud puede quedarse en borrador indefinidamente. | Vigente | 1 dic |
| D9 | Número de remisión | Cuatro dígitos. Al lanzar se arranca en el número en que vaya la empresa ese día (el formato manual del 1 dic ya iba en 5121). El número inicial y los prefijos se fijan en la configuración de la empresa (D19). | Vigente | 1 dic |
| D10 | Formato del PDF de remisión | Formato manual OP-I-F-01 (versión 03, vigencia 23/09/2023); se conserva el código. Columnas E = enviado, R = recibido, P = pendiente, D = devolución (vacía hasta la fase 2). Sin valor unitario ni total. Código, versión, vigencia, logo y datos de contacto salen de la configuración de la empresa. Cantidad real recibida en "Recibido con novedad": incluida en el alcance propuesto; confirmar (P7). | Vigente | 1 y 13 dic |
| D11 | Modo sin conexión | **Sin conexión operativo.** Sin señal se puede: consultar el catálogo, los proyectos y las remisiones descargados; crear y editar solicitudes en cola; escanear el QR de remisiones guardadas en el celular; confirmar elementos; registrar novedades y cantidades recibidas; firmar; y sincronizar al volver la señal. Requieren conexión: autorizaciones, administración, despacho, remisión oficial, consecutivos, documentos definitivos y avisos en tiempo real. Lo creado sin señal se ve como "Provisional" hasta sincronizar. Antes (1 dic): todas las funciones sin conexión. Motivo del cambio: el corte real es corto y casi todos recuperan Wi-Fi el mismo día (10 dic). Aceptada el 14 dic (P1): las solicitudes se crean en obra, a veces sin conexión. | Modificada · aceptada | 13 y 14 dic |
| D12 | Históricos | Los históricos se ven según el perfil y sus permisos. Respaldos: D25. | Vigente | 1 dic |
| D13 | Unidades | "Global" era un ejemplo del documento; las unidades salen de la base definitiva de materiales. | Vigente | 1 dic |
| D14 | Remisión manual | Almacén puede crear una remisión cualquier día sin que se cree una solicitud nueva, pero toda remisión queda ligada a una solicitud. Una solicitud puede tener varias remisiones en días distintos. Confirmado el 14 dic (P3): una remisión de otro día no crea una solicitud nueva, pero siempre indica a qué solicitud pertenece. | Vigente | 10 y 14 dic |
| D15 | Conductor | Sin usuario y sin lista: campo de texto libre en la remisión con el nombre de quien transporta (a veces es un operario en moto), por si ocurre un siniestro en el trayecto. Propuesta: sugerir nombres ya usados mientras se escribe, sin obligar a elegir. Reemplaza la "lista corta de conductores" del 1 dic. Solo el nombre, sin placa ni medio de transporte (P5, 14 dic). | Vigente | 10 y 14 dic |
| D16 | Quién recibe | La remisión no se asigna a nadie. El conductor entrega el QR; el operativo o ingeniero que lo escanea con su sesión queda registrado como receptor y es quien firma. No existe reasignar. Cualquier operativo o ingeniero puede recibir cualquier remisión; si dos la escanean, ellos acuerdan quién firma y queda la primera firma que llega al servidor; el segundo ve "ya recibida por …" (P2, 14 dic). | Vigente | 10 y 14 dic |
| D17 | Catálogo | La líder de servicios y el administrador pueden crear materiales y herramientas en el catálogo. Detalles en P6. | Vigente | 10 dic |
| D18 | Capacidad | Unos 30 usuarios; meta de 30 a 50 a la vez, comprobada con una prueba de carga antes de producción. | Vigente | 10 y 13 dic |
| D19 | Autogestión | Prioridad número uno: la empresa opera y configura el SCM sin el equipo. Paneles dentro de la app para usuarios (crear, desactivar, cambiar perfil, restablecer contraseña), proyectos y clientes, catálogo con importador, configuración de la empresa (formato, logo, consecutivos, opciones del flujo), exportación completa y bitácora con filtros. El `/admin` de Django queda solo para el equipo. La V1 no envía correos: una contraseña olvidada la restablece la líder o el administrador. Manuales por perfil, del administrador y técnico. | Vigente | 11 y 13 dic |
| D20 | Producto reutilizable | ILUX es el primer cliente de un producto configurable. Nada propio de ILUX escrito en el código: nombre, logo, colores, datos del formato, prefijos y unidades salen de la configuración. Una instalación por cliente (single-tenant), sin multiempresa en V1. Opciones del flujo configurables: aprobación del cliente con la casilla Cotización, remisión manual, tiempo de sesión. Infraestructura como código (Dockerfile y especificación de la app). Nombre del producto: T2. | Vigente | 11 y 13 dic |
| D21 | Proyectos y clientes | El proyecto deja de escribirse a mano: lo crean la líder de servicios o el administrador, y los demás lo eligen en una lista desplegable con búsqueda, sin escribir valores nuevos. Un proyecto con historial se archiva, no se borra. La remisión hereda proyecto y cliente de la solicitud. Propuesta: el cliente también sale de una lista y se llena solo al elegir el proyecto (P9). Número de servicio: P10. | Vigente | 11 dic |
| D22 | Tiempo real | Avisos y cambios de estado al instante con WebSockets (Django Channels + Valkey), sin recargar. La API REST es la fuente de verdad; el WebSocket solo avisa (tipo de evento e identificador). Cada aviso queda guardado en una tabla para quien estaba sin señal. | Vigente | 11 y 13 dic |
| D23 | Arquitectura | Monolito modular cliente-servidor: una sola app Django en ASGI (Uvicorn o Daphne) con la API REST (DRF), los WebSockets y la PWA de React. Módulos: cuentas, configuracion, catalogo, proyectos, solicitudes, remisiones, recepcion, notificaciones, auditoria, reportes, sincronizacion. Las reglas de negocio y los cambios de estado viven solo en la capa de servicios. Sin microservicios. Detalle en `docs/adr/`. | Vigente | 13 dic |
| D24 | Infraestructura | DigitalOcean: App Platform (1 GiB), PostgreSQL gestionado y Valkey gestionado, en la misma red privada, región Nueva York; copia externa semanal en otro proveedor. Cuentas a nombre de ILUX y pagadas por ILUX; el equipo entra como miembro. Pasar a 2 GiB solo con evaluación y aprobación de ILUX. Entorno de pruebas con base de desarrollo. Subdominio de la empresa (por ejemplo `scm.ilux.com.co`). Monitoreo con DigitalOcean Uptime y Sentry. | Vigente | 13 dic |
| D25 | Almacenamiento y respaldos | Datos, firmas (tabla aparte) y PDF oficiales (versionados, nunca sobrescritos) en PostgreSQL. PDF provisionales y Excel se generan cuando se piden. La copia en el celular (IndexedDB) es solo para trabajar sin señal y se borra al cerrar sesión. Capa de almacenamiento desacoplada para sumar otro servicio después; sin DigitalOcean Spaces en V1; nada permanente en el disco efímero de App Platform. Respaldo 3-2-1: diario automático con 7 días y punto en el tiempo; copia externa semanal cifrada, guardada 12 semanas; prueba de restauración trimestral con acta. Metas propuestas: perder como máximo minutos de datos y volver a operar en menos de 4 horas. Falta medir el tamaño real de los documentos. | Vigente | 13 dic |
| D26 | Seguridad | Base de datos sin acceso público, solo por red privada, con TLS verificado y cifrado en reposo; la app usa un usuario de base de datos sin privilegios y las migraciones otro; la bitácora no se puede modificar ni borrar desde la app. HTTPS y WSS con HSTS. Sesión con cookie HttpOnly, Secure y SameSite (no un token guardado en el navegador); contraseñas con Argon2; bloqueo por intentos fallidos; la sesión vence a las horas configuradas desde que se inicia; los usuarios se desactivan, no se borran. CSRF, límite de peticiones, CSP y `check --deploy` sin advertencias. El QR lleva un identificador firmado y abrirlo exige sesión. Secretos solo en variables del proveedor; Dependabot, pip-audit y npm audit; todo cambio entra por PR con el CI en verde; repositorio privado antes de producción (T1); OWASP ZAP sin hallazgos altos. Ley 1581 de 2012: ILUX es responsable del tratamiento y el equipo encargado; guardar solo lo necesario (revisar si la cédula hace falta). Cambios del 14 dic: sin doble factor ni cierre por inactividad, porque alargan el ingreso y no hacen falta para el uso de ILUX (los compensan el bloqueo por intentos, el límite de peticiones y la sesión con vencimiento); la aprobación de otro integrante en los PR deja de ser obligatoria. | Modificada | 13 y 14 dic |
| D27 | Propiedad del código | No hay contraprestación a EAFIT. El equipo conserva el código y puede reutilizarlo; ILUX recibe una licencia perpetua, no exclusiva, de uso interno, sin límite de usuarios, con copia del código. Los datos de ILUX son de ILUX y no se reutilizan. La entrega debe permitir que ILUX cambie de proveedor de mantenimiento. | Vigente | 13 dic |
| D28 | Condiciones de entrega | **Plazo (propuesta final del 15 dic):** dos meses de implementación, tentativamente enero y febrero de 2027, contados desde la formalización del contrato y la disponibilidad de la información y los accesos iniciales. La fecha de inicio queda sin fijar hasta que eso ocurra. **Objetivo interno del equipo:** 40 días (era el plazo de la propuesta del 13 dic: "40 días calendario desde la firma del contrato, el anticipo, la información inicial y los accesos"). Las condiciones de pago están en la propuesta y en el contrato, no en este repositorio. Hitos de entrega: flujo completo (milestone `v1.0-β`) y producción con acta (`v1.0 Producción`). Entrega con acta firmada (alcance V1, pruebas de aceptación, producción, configuración, capacitación, código fuente y documentación), sin aceptación automática; el soporte y la garantía empiezan con la aceptación. Fuera del alcance: fase 2, integraciones y correo. | Modificada · falta formalizar el contrato | 13 y 15 dic |
| D29 | Remisión no entregada | Estado "Pendiente de entrega" para una remisión despachada que no llegó (siniestro, no entrega u otra causa). Lo marcan almacén o la líder, con motivo obligatorio. Reemplaza el "estado de excepción" propuesto. | Vigente | 14 dic |

## Pendientes con ILUX

Respuestas del 14 dic (P1–P9). Sigue abierto P10; P11 y P12 se resuelven en el arranque (issue "Arranque tras la aprobación").

| # | Pregunta | Respuesta (14 dic) | Estado |
|---|---|---|---|
| P1 | ¿Aceptan el alcance sin conexión operativo (D11)? | Sí: las solicitudes se crean en obra, que puede no tener conexión | Cerrada (D11) |
| P2 | ¿Quién puede recibir una remisión? ¿Qué pasa si dos escanean la misma? | Cualquiera; entre ellos deciden quién firma y queda la primera firma | Cerrada (D16) |
| P3 | Remisión manual: ¿cómo se relaciona con la solicitud? | No se crea una solicitud nueva; la remisión siempre indica a qué solicitud pertenece. Siguen como propuesta: solo sobre solicitudes autorizadas y sí puede llevar elementos que no estaban (almacén edita hasta el final, D5) | Cerrada (D14) · propuesta en lo demás |
| P4 | ¿Hay estado por siniestro o no entrega? ¿Quién lo marca? | Sí: "Pendiente de entrega", lo marcan la líder o almacén con motivo | Cerrada (D29) |
| P5 | Conductor: ¿solo el nombre o también placa? | Solo el nombre | Cerrada (D15) |
| P6 | Catálogo: ¿solo la líder y el administrador crean elementos, sin aprobación? | Sí | Cerrada (D17) |
| P7 | ¿En "Recibido con novedad" se registra la cantidad real recibida? | Sí (columna R) | Cerrada (D10) |
| P8 | ¿Cuántas solicitudes y remisiones hay al mes? | 200 o más | Cerrada |
| P9 | ¿Solo la líder y el administrador crean proyectos? ¿El cliente también va en lista? | Sí a ambas; el cliente se llena al elegir el proyecto | Cerrada (D21) |
| P10 | ¿Qué es el número de servicio y pertenece al proyecto o a cada solicitud? | — | Abierta: preguntar a ILUX qué es |
| P11 | ¿La cuenta de DigitalOcean queda a nombre de ILUX y con su tarjeta? | — | En el arranque |
| P12 | ¿Qué subdominio se usa y quién administra el DNS de ilux.com.co? | — | En el arranque |

## Pendientes del equipo

| # | Tema |
|---|---|
| T1 | Volver privado el repositorio antes de producción y decidir si se paga GitHub Team (las ramas protegidas en repos privados lo requieren). |
| T2 | Nombre del producto (no debe ser "ILUX": ILUX es el primer cliente). |
| T3 | Quién factura y qué retenciones aplican. |
| T4 | Contrato corto: alcance, pagos, licencia y datos personales. |

## Diseño de la Fase 0

Las propuestas técnicas (estados de la remisión, qué se descarga al celular, eventos en vivo, permisos y modelo de datos) quedaron en `docs/diseno/` (issue #17). Sus preguntas abiertas son Q1–Q10 en `docs/diseno/README.md`; las que dependen de ILUX se pasan a esta tabla como Pxx cuando se pregunten.
