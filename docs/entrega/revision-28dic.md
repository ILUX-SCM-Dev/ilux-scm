# Revisión del 28 de diciembre

Después del [cierre de la V1](informe-cierre-v1.md) se revisó la app completa sobre `8c3810a`, con datos inventados, en celular (360 px), tableta (820 px) y computador (1366 px). Salieron 25 hallazgos y se agregó una pantalla nueva: el tablero de la directora ([D32](../decisiones.md)).

Los números remiten al issue, que enlaza su PR.

## Hallazgos

| N.º | Qué pasaba | Issue |
|---|---|---|
| AUD-86 | Si el logo no cargaba, quedaba una imagen rota y «Salir» se salía de la pantalla | #278 |
| AUD-87 | Al recrear la base, el navegador mostraba el logo anterior | #278 |
| AUD-88 | Nadie avisaba que a la empresa le faltaba el nombre o el logo | #278 |
| AUD-89 | El logo se veía pequeño | #278 |
| AUD-90 | Cada base nueva salía como «Mi empresa». Ahora se configura con un comando | #279 |
| AUD-91 | El logo y el ingreso gastaban el límite de peticiones de toda la oficina | #281 |
| AUD-92 | El logo no salía sin señal | #282 |
| AUD-93 a 103 | Títulos en el centro, un campo gigante, otra letra en los avisos, fechas y estados disparejos, y textos que prometían cosas que no están | #284 |
| AUD-104 | En el celular, las listas cortaban el estado y la cantidad | #286 |
| AUD-105 | Inicio no mostraba todo ni lo que espera por la persona, y los filtros se perdían al recargar | #288 |
| AUD-106 | El operativo no podía ver las remisiones de sus solicitudes, aunque la matriz lo permite | #291 |
| AUD-107 | El aviso de una solicitud cancelada no abría en almacén | #291 |
| AUD-108 | Al archivar un proyecto, sus remisiones en camino desaparecían del celular | #289 |
| AUD-109 | Al escanear una remisión sin despachar, el mensaje no decía qué hacer | #291 |
| AUD-111 | Números partidos en dos renglones, «1 elementos» y etiquetas desniveladas | #298 |

AUD-110 es el registro del tablero (#293, #294 y #297).

## Revisión humana

#281 (límite de peticiones), #282 (logo sin señal) y #289 (remisiones en el celular) tocan seguridad o el trabajo sin señal: su PR lo aprueba una persona del equipo antes de mezclarlo.

## Cómo se comprobó

- **Pantallas:** todas las rutas con los cinco perfiles, a 360, 390, 820, 1366 y 1920 px, con la empresa configurada y sin configurar: 490 capturas medidas. Ninguna se sale de la pantalla ni corta un estado o una cantidad.
- **Flujo completo**, en celular y en computador, con un tramo sin señal: pedir, corregir, aprobar, firmar, preparar, generar, despachar y recibir con novedad. El tablero, abierto todo el tiempo, cambió solo en cada paso.
- **Tablero contra listas:** 54 cifras, con tres combinaciones de filtros y 2.021 solicitudes. Todas coinciden con el total de la lista que abren.
- **Aceptación:** 10 casos nuevos ([casos](../aceptacion/casos.md)). Los 10 cumplen.

Se hizo en un navegador que imita el celular. **Falta probarlo en celulares reales.**

## Lo que decide ILUX

Salieron siete preguntas sobre cómo trabajan. No se programó ninguna: están en [pendientes de ILUX](pendientes-ilux.md), de R1 a R6 y la del tablero (D32).
