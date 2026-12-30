# Revisión del 30 de diciembre

Octava revisión de la app, sobre `30afedf`, pensada para quien usa poco la tecnología y trabaja en una obra con el celular en la mano. Salieron 17 hallazgos. Se hizo con datos inventados, a 360, 820 y 1366 px. No cambió ninguna regla de negocio, permiso ni estado.

Los números remiten al issue, que enlaza sus PR.

## Hallazgos

| N.º | Qué pasaba | Cómo quedó | Issue |
|---|---|---|---|
| AUD-127 | Un elemento elegido y sin agregar se perdía al enviar o guardar | La app avisa, lleva el cursor a ese elemento y dice qué tocar | #340 |
| AUD-128 | «Todo llegó bien» borraba las novedades ya escritas | Marca solo lo que falta. Si ya hay novedades, las conserva y dice «Lo demás llegó bien» | #341 |
| AUD-129 | Al salir de la pantalla se perdía lo marcado o cambiado | Sigue ahí al volver, tanto al recibir como al preparar o modificar | #342 |
| AUD-130 | Con muchas novedades, un carácter invisible o una imagen dañada, el PDF o el Excel no bajaba | Bajan siempre | #343 |
| AUD-131 | El usuario con mayúsculas no entraba, y una clave nueva no quitaba el bloqueo | Entra igual, y restablecer la clave quita el bloqueo | #344 |
| AUD-132 | La clave temporal salía donde no se veía | Sale en una ventana al frente, y restablecer pregunta antes | #345 |
| AUD-133 | La campana del operario no cambiaba sola | Cambia cuando su remisión avanza | #346 |
| AUD-134 | Almacén no veía lo que estaba sin despachar ni lo que no llegó | Sale arriba de la Bandeja | #347 |
| AUD-135 | Un envío que fallaba detenía a los demás | Los demás salen, y Pendientes dice cuál no se ha podido enviar | #348 |
| AUD-136 | Buscar dos palabras no encontraba si estaban en campos distintos | Encuentra | #349 |
| AUD-137 | El catálogo no se podía corregir, y al importar quedaban grupos repetidos | Se corrige con «Editar», e importar deja lo mismo que crear a mano | #350 |
| AUD-138 | Los reportes no filtraban lo archivado, y la exportación no traía las solicitudes | Filtran lo archivado, y la exportación trae las solicitudes y qué cambió | #351 |
| AUD-139 | Las listas largas se encogían y saltaban con cada aviso | Se quedan donde estaban | #352 |
| AUD-140 | Si la cámara no abría, el mensaje era técnico | Dice por qué y qué hacer | #353 |
| AUD-141 | En el celular, el menú tapaba «Descartar» y había letra de 12 px | Nada queda tapado y la letra es más grande | #354 |
| AUD-142 | Configuración actuaba sin preguntar y borraba lo escrito si otra persona guardaba | Pregunta, conserva lo escrito y dice qué cambió | #355 |
| AUD-143 | Mensajes técnicos: «throttled», «Error del servidor (500)» | Dicen qué pasó y qué hacer | #356 |

Al revisar el AUD-143 apareció algo más serio. Con un wifi que contesta con su propia página, por ejemplo una que pide aceptar términos, la app creía que lo hecho sin señal ya se había enviado y lo quitaba de Pendientes. Ahora se queda y sale después.

## Revisión humana

Tocan el ingreso o el trabajo sin señal, así que los aprueba una persona del equipo antes de mezclarlos: #361 (ingreso), #362 y #377 (lo que se deja a medias), #366 (la cola) y #381 (el wifi con página propia).

## Cómo se comprobó

- **Pruebas:** cada corrección tiene al menos una que falla sin ella. Con los cinco PR que esperan revisión, el backend pasó de 555 a 591 y el front de 418 a 574.
- **Flujo completo en el navegador**, con los cinco perfiles: pedir, devolver, corregir, aprobar, firmar, preparar, despachar, recibir con novedades y recibir sin señal.
- **Letra del navegador al doble**, a 360 px, en las pantallas que cambiaron.

Se hizo en un navegador que imita el celular. **Falta probar la cámara en celulares reales.**

## Quedó anotado aparte

- #378: al cambiar de filtro, todas las filas salen como «Nueva».
- #379: al abrir recibir, a veces la unidad sale con su código.
