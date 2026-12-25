# Informe de cierre de la V1

24 de diciembre de 2026. Trabajo del 23 y el 24 de diciembre para dejar la V1 lista en local.

**En resumen:** la V1 está completa y probada en local. Todo lo que se podía hacer sin las cuentas de ILUX está en `main`. Está lista para un entorno de pruebas; para producción faltan datos y decisiones de ILUX, y repetir allá las pruebas.

Cada resultado dice cómo se sabe:

- **Ejecutado:** se corrió y se vio el resultado.
- **Inspección:** se leyó el código o la configuración, sin correrlo.
- **Externo:** solo se puede comprobar con las cuentas de ILUX o con un celular real.

## 1. Commits

| | `main` |
|---|---|
| Inicial | `9abc859` (23 dic) |
| Final | `348df0a` (#273), el último cambio del programa. Después solo entraron documentos y la prueba de carga: #274 y este informe |

## 2. Pruebas

Ejecutado.

| | Inicial | Final |
|---|---|---|
| Backend | 414 en verde | 496 en verde |
| Frontend | 273 en verde | 287 en verde |
| Formato, estilo, migraciones, `check --deploy`, build e imagen Docker | Sin errores | Sin errores |
| Vulnerabilidades conocidas | Una, exceptuada | La misma (punto 9) |

**Instalación desde cero, ejecutada:** una copia nueva de GitHub, siguiendo solo el README. En menos de 5 minutos la app respondía y los cinco usuarios de demostración entraban. Se hizo con Python 3.14, el de ese computador; el README pide 3.12, que es el que usan el CI y la imagen de producción.

## 3. Hallazgos

| Hallazgo | Estado |
|---|---|
| AUD-45, 46 y 48 | **Sin definición.** No quedó escrito en qué consistían. No se reconstruyeron de memoria |
| AUD-47 | Ya cumplía: el documento dice qué versión tiene la firma |
| AUD-49 | **Pendiente de ILUX**: modificar una recibida con novedades. Hay prueba de lo que hace hoy (#212) |
| AUD-50 | Corregido (#206): los decimales se validan con la versión que se firma |
| AUD-51 | Ya cumplía. Prueba agregada (#212) |
| AUD-52 | Corregido (#208): los documentos conservan el nombre con que se firmó |
| AUD-53 | Documentado (#211): qué queda del prototipo |
| AUD-54 | Paquete de documentos (#260, punto 8) |
| AUD-55, 56, 57 y 59 | Corregidos (#205, #219, #220 y #207): Excel consolidado |
| AUD-58 | Hecho (#224): comando que dice qué firmas no tienen imagen |
| AUD-60 | Revisado (#221): la excepción de Pillow sigue siendo válida |
| AUD-61 | Corregido (#236): el límite de peticiones y la bitácora usan la IP real |
| AUD-62 | Corregido (#182): la bitácora muestra «antes → después» |
| AUD-63 | Corregido (#214): una recepción reenviada no se ve rechazada |
| AUD-64 | Corregido (#216): la hora de «Ya la recibió…» |
| AUD-65 | Corregido (#218): la exportación completa no carga los PDF |
| AUD-66 | Corregido (#223): opciones de cada elemento al recibir |
| AUD-67 | Corregido (#228): chequeo de salud en la plataforma |
| AUD-68 | Corregido (#232): intentos simultáneos de clave |
| AUD-69 | Corregido (#234 y #235): datos mal formados responden 400 |
| AUD-70 | Corregido (#238): los errores 500 dejan su traza |
| AUD-71 | Corregido (#253): la app usa 10 conexiones a PostgreSQL como máximo y, al actualizar, las dos versiones caben en el plan |
| AUD-72 | Corregido (#243): el historial lee la configuración una vez |
| AUD-73 | Corregido (#254): los avisos seguidos se juntan y la copia sin señal no se queda vieja |
| AUD-74 | Corregido (#250): una prueba dependía de la velocidad del equipo |
| AUD-75 | Corregido (#248): cada hoja dice de qué documento es |
| AUD-76 | Corregido (#252): una remisión anulada no dice que está pendiente |
| AUD-77 | Corregido (#263): el mensaje de «no encontrado» en español |
| AUD-78 | Corregido (#264): la pantalla no muestra códigos internos |
| AUD-79 | **Pendiente** (#251): la limpieza diaria no está programada. Necesita la cuenta de DigitalOcean. No afecta el uso |
| AUD-80 | Corregido (#257): el canal de avisos se caía solo cuando no había mensajes |
| AUD-81 | Corregido (#261): el celular baja el catálogo solo si cambió |
| AUD-82 | Corregido (#262): la app no cierra tan pronto las conexiones quietas |
| AUD-83 | Corregido (#269): una prueba de la pantalla dependía de la velocidad del equipo |
| AUD-84 | Corregido (#271): al guardar un despacho, la pantalla podía decir que lo cambió otra persona. Salió en el recorrido final |
| AUD-85 | Corregido (#273): en el celular, las tablas de Usuarios y Unidades se salían de la pantalla. Salió en el recorrido final |

## 4. Rendimiento

Ejecutado, en local.

**Excel consolidado** ([detalle](../operacion/rendimiento.md)): con 100 remisiones de 50 elementos pasó de 28 s a 1,6 s, y con 500, de 380 s a 8,1 s.

**Carga** ([detalle](../operacion/carga.md)): con la imagen de producción limitada a 1 CPU y 1 GiB.

| | Fallas | La mitad de las respuestas | El 95 % |
|---|---|---|---|
| 50 personas, ritmo normal | 0 de 2.020 | 0,3 s | 1,1 s |
| 30 personas trabajando sin parar | 0 de 7.889 | 0,2 s | 1,6 s |
| 50 personas trabajando sin parar | 0 de 16.572 | 0,4 s | 3,7 s |
| Lo mismo, con la versión del 23 en la noche | 6.801 de 18.532 | 1,1 s | 23,6 s |

- En ninguna corrida hubo números repetidos, saltados ni recepciones duplicadas.
- **No se cumple** la meta de 500 ms para todas las respuestas (#68). Lo que hace cada persona a ritmo normal sí la cumple: 0,4 s. Lo que tarda es la actualización de todas las pantallas a la vez.
- Para el volumen de ILUX, unas 100 solicitudes al mes, 1 GiB alcanza. **Externo:** confirmarlo en DigitalOcean.

## 5. Respaldo y restauración

Ejecutado el 23 de diciembre ([detalle](../operacion/respaldos.md)). Copia cifrada de 1,5 MB en 2 s; restaurada y comprobada en 9 s. Las 36 tablas, 24 firmas, 17 PDF de remisión y 8 soportes quedaron iguales. La app abrió la base restaurada. Rechazó una copia dañada y no dejó restaurar sobre una base con datos.

**Externo:** repetirlo con la base de DigitalOcean y medir contra la meta de 4 horas.

## 6. Seguridad

Punto por punto, en la [lista de D26](../operacion/seguridad.md).

- **Ejecutado:** escaneo base de ZAP sobre la versión final. 0 fallas, 5 avisos menores ya revisados y 63 comprobaciones que pasan.
- **Ejecutado:** 19.595 peticiones de ataque a la API con sesión de administrador, sin ningún error 500. El único aviso grave, inyección SQL, es un falso positivo comprobado.
- **Ejecutado:** cada perfil contra cada acción. Coincide con la matriz de permisos.
- **Externo:** certificado de la base, IP real detrás de la plataforma, usuarios de la base y avisos de caída.
- **Del equipo:** repositorio privado antes de producción (T1) y encender la búsqueda de claves de GitHub, que está apagada.

## 7. Aceptación

Ejecutado. De los [57 casos](../aceptacion/casos.md), **51 se corrieron en local y los 51 cumplen**: 28 con peticiones al servidor, 19 de las dos formas y 4 solo en el navegador.

**Recorrido final, ejecutado sobre `348df0a`:** los cinco perfiles en celular (360 px) y en computador, con un tramo sin señal: crear una solicitud, y recibir con novedad y firma, que se envían solas al volver la señal. Completo en los dos tamaños, sin nada que se salga de la pantalla. El recorrido anterior encontró AUD-84 y AUD-85. Se hizo en un navegador que imita el celular, no en un celular real.

**Externo:** 6 casos. Escanear con la cámara un QR impreso, abrir la app instalada sin señal, y repetir respaldo, carga, seguridad y monitoreo en DigitalOcean.

## 8. Documentos de ejemplo

Ejecutado. El comando `documentos_ejemplo` genera 55 archivos con datos inventados: 27 PDF y 28 Excel, con solicitudes, remisiones y recepciones en sus distintos estados y versiones, documentos de hasta 200 elementos y el consolidado. Quedan en `artefactos/documentos/`, que no se sube al repositorio.

Se revisaron 27 PDF hoja por hoja, 28 Excel y los 16 códigos QR. Salieron dos defectos, ya corregidos: desde la hoja 2 no se sabía de qué documento era (AUD-75) y una remisión anulada decía «pendiente de recepción» (AUD-76).

## 9. Dependencias y épicas

- **Dependabot:** sus dos PR quedaron mezclados (#149 y #150). Hay 2 alertas abiertas, de gravedad media, en `minimatch`. Solo la usan las herramientas de desarrollo.
- **pip-audit:** una excepción, CVE-2026-137940 de Pillow. No hay versión corregida y la app no usa esa función. Revisarla cuando salga una.

**Épicas.** Todos los sub-issues de las seis primeras están cerrados. Aun así, no se cerró ninguna: lo decide el equipo. La #57, de producción, sigue abierta hasta la entrega.

| Épica | Evidencia | Falta para cerrarla | Recomendación |
|---|---|---|---|
| #14 Alineación | 5 de 5. Requerimientos, decisiones, ADR y diseño en `docs/`; etiqueta `v0.1-prototipo`; los PR cierran sus issues | Contrato, información y accesos de ILUX. Los milestones no tienen fecha | Esperar |
| #18 Fundaciones | 11 de 11. Pide que la app corra en Docker igual que en producción y con los perfiles nuevos: la imagen de producción corre en local con PostgreSQL y Valkey, y el recorrido usa los cinco perfiles | Nada | **Cerrar** |
| #26 Solicitudes | 13 de 13. Casos A, B, C y F1 cumplen | La demo 1 con ILUX: la líder y un operativo prueban el formulario | Cerrar después de la demo |
| #38 Almacén | 9 de 9. Preparar, generar (también manuales), despachar, modificar y anular. Casos D y H cumplen | Nada. AUD-37, AUD-40 y #44 son preguntas de mejora | **Cerrar** |
| #47 Recepción | 10 de 10. Casos E y F cumplen, salvo la cámara | La demo 2 con ILUX: el flujo completo | Cerrar después de la demo |
| #52 Reportes | 11 de 11. Excel, historial, bitácora, avisos, búsqueda y administración. Casos G, H e I cumplen | Nada | **Cerrar** |

## 10. Qué falta para producción

| Issue | A. Hecho en local | B. Necesita el entorno | C. Decide ILUX | D. Necesita aprobación formal |
|---|---|---|---|---|
| #2 Seguridad | Lista de D26, pruebas y ZAP | Repetir ZAP, certificado, IP real, claves nuevas y avisos | Ley 1581 y cédula | Repositorio privado (T1, equipo) |
| #4 Aceptación | 51 casos y guion de la demo | 6 casos | Quién prueba y cuándo; piloto | Casos firmados |
| #5 Catálogo | Importador, vista previa y guía | Cargarlo | Entregar el archivo definitivo | — |
| #9 Despliegue | Imagen, especificación y guía | Todo el despliegue | Cuenta (P11) y dominio (P12) | Aprobar el gasto |
| #12 Manuales | Cinco por perfil y el técnico | — | Fechas de capacitación | — |
| #58 Respaldos | Guiones y simulacro | Primera copia y restauración reales | Dónde se guarda y quién custodia la clave | — |
| #68 Carga y ZAP | Medidas en local | Repetirlas allá | Pasar a 2 GiB, solo si hace falta | Aprobar ese costo |
| #69 Entrega | Plantilla del acta | Producción funcionando | Responsables de cada acceso | Firma del acta |

## 11. PR e issues abiertos

**PR abiertos:** ninguno. Los que tocaban la sesión, el trabajo sin señal o la base de datos los aprobó el equipo antes de mezclarlos: #150, #206, #208, #214, #232, #235, #236, #253, #254 y #261.

**Issues abiertos, 20:**

- **Esperan a ILUX o el entorno (tabla de arriba):** #2, #4, #5, #9, #12, #58, #68 y #69.
- **Para programar al desplegar:** #251, la limpieza diaria.
- **Épicas:** #14, #18, #26, #38, #47, #52 y #57.
- **Fuera de la V1:** #7 devoluciones, #8 herramientas sin código, #11 correo y #209 retirar el prototipo.

## 12. ¿Se puede desplegar en el entorno de pruebas?

**Sí, para un entorno de pruebas con datos inventados, apenas exista la cuenta de DigitalOcean (P11).**

Para **producción**, todavía **no**. Lo bloquea, en este orden: las respuestas y los datos de ILUX ([lista](pendientes-ilux.md)), repetir en DigitalOcean la carga, el respaldo y la seguridad, y la firma de los casos de aceptación.

## Horas

Tiempo de trabajo que se puede medir por la actividad del repositorio. No incluye revisiones ni reuniones del equipo.

| Día | Horas |
|---|---|
| 23 de diciembre | 14:20 a 15:14 y 16:08 a 19:56: 4,7 h |
| 24 de diciembre | 7:55 a 11:56 y 17:01 a 19:10: 6,2 h |

**Pendiente del equipo:** pasarlas al Project de GitHub. El acceso con el que se trabajó no permite escribir allá.
