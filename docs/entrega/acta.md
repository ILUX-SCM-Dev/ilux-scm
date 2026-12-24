# Acta de entrega y aceptación — SCM

> **Plantilla.** Se llena el día de la entrega. Las condiciones comerciales están en el contrato, no aquí. La copia firmada **no se sube a este repositorio**: lleva nombres y firmas. La guarda cada parte.

**Lugar y fecha:** ______________________

**Entre:**

| | Nombre | Cargo o rol |
|---|---|---|
| Por ILUX Ingeniería S.A.S. | | |
| Por el equipo de desarrollo | | |

## 1. Qué se entrega

El **Sistema de Control de Materiales y Remisiones Digitales (SCM), versión 1**, con el alcance de la sección 2 del [`PRD`](../PRD.md):

- Solicitudes de materiales, herramientas, equipo de seguridad y cotizaciones, con revisión, devolución, aprobación del cliente y firma.
- Preparación, remisiones parciales, versiones, anulación y despacho.
- Recepción con código QR, novedades y firma, también sin señal.
- Documentos en PDF y Excel, reporte consolidado, avisos en vivo y bitácora.
- Administración de usuarios, clientes, proyectos, catálogo, unidades y empresa.

**No hace parte de esta versión:** inventario y existencias, precios y pagos, integración con SAG, devolución de herramientas, avisos por correo, usuario para el conductor, varias empresas en una instalación, segundo factor de autenticación y cierre por inactividad.

## 2. Pruebas de aceptación

| | |
|---|---|
| Casos realizados por ILUX | ____ de 57 |
| Cumplen | ____ |
| Pendientes acordados (número, qué falta y fecha) | |

Los [casos firmados](../aceptacion/casos.md) van como **Anexo 1**.

## 3. Entregables

| Entregable | Dónde está | Recibido |
|---|---|---|
| Aplicación en producción | Dirección: ______________ | ☐ |
| Entorno de pruebas | Dirección: ______________ | ☐ |
| Código fuente, con su historial | Copia entregada en: ______________ · commit: ______________ | ☐ |
| Manuales por perfil | [`docs/manuales/`](../manuales/README.md) | ☐ |
| Manual técnico y guías de operación | [`tecnico.md`](../manuales/tecnico.md) y [`docs/operacion/`](../operacion/) | ☐ |
| Diseño y decisiones | [`docs/diseno/`](../diseno/README.md), [`docs/adr/`](../adr/README.md) y [`decisiones.md`](../decisiones.md) | ☐ |
| Resultado de la prueba de carga y de la revisión de seguridad en producción o pruebas | **Anexo 2** | ☐ |
| Simulacro de restauración | **Anexo 3** | ☐ |

## 4. Configuración y carga inicial

| | Fecha | Quién | Listo |
|---|---|---|---|
| Datos de la empresa, logo y códigos de los formatos | | | ☐ |
| Unidades y catálogo: ____ elementos | | | ☐ |
| Clientes y proyectos: ____ y ____ | | | ☐ |
| Usuarios: ____, con dos administradores | | | ☐ |
| Próximo número de remisión: ____ | | | ☐ |

## 5. Capacitación

| Perfil | Fecha | Quién la dio | Asistentes |
|---|---|---|---|
| Operativo e Ingeniería | | | |
| Almacén | | | |
| Líder y director | | | |
| Administrador | | | |
| Tecnología (operación y respaldos) | | | |

La lista de asistencia va como **Anexo 4**.

## 6. Accesos

Todas las cuentas quedan **a nombre de ILUX**. El equipo solo entra como miembro, y se puede retirar.

| Cuenta | A nombre de ILUX | Responsable en ILUX | Acceso del equipo: se queda o se retira |
|---|---|---|---|
| DigitalOcean | ☐ | | |
| Dominio y DNS | ☐ | | |
| Monitoreo | ☐ | | |
| Repositorio o copia del código | ☐ | | |
| Copia externa de los respaldos | ☐ | | |
| Gestor donde están las claves | ☐ | | |

**Claves que ILUX debe custodiar:** la de cifrado de los respaldos y `DJANGO_SECRET_KEY`. Se entregan por un medio seguro, nunca en este documento. Sin la primera no se pueden abrir los respaldos. Sin la segunda dejan de servir los QR ya impresos.

☐ Entregadas y comprobadas: ILUX abrió un respaldo con su clave.

## 7. Código y datos

- El equipo conserva la propiedad del código. ILUX recibe una licencia de uso interno perpetua y no exclusiva, sin límite de usuarios, con copia del código (D27).
- Los datos son de ILUX. El equipo no los reutiliza ni conserva copias después de la entrega, salvo las que ILUX autorice para el soporte.
- Con lo entregado, otro proveedor puede mantener el sistema.
- ILUX es responsable del tratamiento de los datos personales (Ley 1581 de 2012). El equipo los trata solo para prestar el servicio.

## 8. Garantía y soporte

Empiezan en la **fecha de firma de esta acta** (D28). La duración, el alcance y la forma de pedir soporte son los del contrato.

Canal para reportar un problema: ______________________

## 9. Aceptación

ILUX declara que probó el sistema y que lo recibe:

☐ a satisfacción

☐ con los pendientes de la sección 2, que no impiden usarlo

Sin esta firma no hay aceptación: el paso del tiempo no la reemplaza.

| | Nombre | Documento | Firma | Fecha |
|---|---|---|---|---|
| Por ILUX | | | | |
| Por el equipo | | | | |
