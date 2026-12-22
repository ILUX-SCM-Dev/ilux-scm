# 06 · Dónde vive cada dato (D25)

| Dato | Dónde | Por cuánto tiempo | Respaldo |
|---|---|---|---|
| Usuarios, perfiles, configuración, unidades, consecutivos | PostgreSQL | Siempre (se desactivan, no se borran) | Respaldo 3-2-1 (D25, #58) |
| Catálogo, proyectos, clientes | PostgreSQL | Siempre | 3-2-1 |
| Solicitudes, remisiones con sus versiones, recepciones | PostgreSQL | Siempre | 3-2-1 |
| Firmas (PNG y huella SHA-256) | PostgreSQL, tabla `Firma` aparte | Siempre; nunca se modifican | 3-2-1 |
| Logo de la empresa | PostgreSQL (`Empresa.logo`) | Mientras esté configurado | 3-2-1 |
| PDF oficiales (remisión por versión, soporte de recepción, solicitud autorizada) | PostgreSQL (`DocumentoPDF`), detrás de la capa `reportes.almacen` | Siempre; versionados, nunca sobrescritos | 3-2-1 |
| PDF provisionales y Excel | Se generan al pedirlos | No se guardan | — |
| Bitácora | PostgreSQL (`Registro`), solo inserción | Siempre | 3-2-1 |
| Avisos guardados | PostgreSQL (`Notificacion`) | Propuesta: 180 días; los leídos se pueden purgar | 3-2-1 |
| Respuestas de la cola sin conexión | PostgreSQL (`AccionSincronizada`) | 30 días | No hace falta |
| Sesiones | Base (`django_session`) en V1 | Hasta que vencen (12 h) | No hace falta |
| Intentos fallidos de inicio de sesión | Valkey (caché) | 15 minutos | No hace falta |
| Grupos de WebSocket y mensajes en tránsito | Valkey (capa de canales) | Segundos | No hace falta |
| Copia para trabajar sin señal | IndexedDB del celular (ver [05](05-sin-conexion.md)) | Hasta cerrar sesión | No se respalda: la verdad está en el servidor |
| Archivos subidos al servidor | **Ninguno en disco**: App Platform tiene disco efímero (D25) | — | — |

Notas:
- Las firmas del prototipo están en `FileField` (disco). Al pasar a la tabla `Firma` con bytes, una migración copia las existentes y deja de usar `MEDIA_ROOT` (estaba prevista para el #50 y no se hizo: ver abajo).
- Tamaño (Q10): con 200+ solicitudes y sus remisiones al mes, y PDF de 100–300 KB por versión, se calcula 1–2 GB al año. La base gestionada más pequeña de DigitalOcean tiene 10 GB, así que alcanza por varios años, pero se mide en la Fase 3 con PDF reales. Si no alcanza, solo cambia `reportes.almacen` (por ejemplo a Spaces), sin tocar el resto.
- Nada de esto lleva datos reales de ILUX en el repositorio: los datos de prueba se inventan (el repositorio es público hasta T1).

## Estado en `main` (22 dic)

La tabla de arriba es el diseño. Lo que hay hoy:

| Dato | Dónde está hoy | Pendiente |
|---|---|---|
| Firmas de autorización (`Autorizacion.imagen`) y de recepción (`Recepcion.firma`) | Disco (`FileField` en `MEDIA_ROOT`), con su huella SHA-256 en la base | Pasarlas a PostgreSQL con su migración (#156). En App Platform el disco se borra en cada despliegue |
| PDF oficial de cada versión de remisión | PostgreSQL: `VersionRemision.pdf_oficial` (bytes) y `pdf_sha256`, guardado al generar o modificar y nunca sobrescrito | No existen `DocumentoPDF` ni `reportes.almacen`: el PDF va en la misma fila de la versión |
| PDF de la solicitud autorizada | Se genera al pedirlo, desde la foto que guardó la firma (`Autorizacion.contenido`) | No se guarda |
| Soporte de recepción | No existe | #51 |
| Logo de la empresa | PostgreSQL (`Empresa.logo`, bytes) | — |
