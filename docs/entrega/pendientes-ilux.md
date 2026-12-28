# Lo que falta por parte de ILUX

El sistema está construido y probado con datos inventados. Para ponerlo en producción necesitamos de ILUX decisiones, información y accesos. Está ordenado por lo que más frena.

## 1. Sin esto no podemos salir a producción

| N.º | Qué necesitamos | Quién | Para qué | Respuesta |
|---|---|---|---|---|
| 1 | **Cuenta de DigitalOcean a nombre de ILUX**, con su medio de pago, y el equipo invitado como miembro (P11) | Gerencia y Tecnología | Es donde va a funcionar el sistema | |
| 2 | **La dirección web**, por ejemplo `scm.ilux.com.co`, y quién puede crearla (P12) | Tecnología | Queda impresa en los códigos QR. **Si cambia después, los papeles ya entregados dejan de abrir** | |
| 3 | **El catálogo definitivo**: código, nombre, unidad y grupo de cada elemento | Compras y Almacén | Hoy solo hay datos de prueba. El formato está en la [guía de carga inicial](../operacion/carga-inicial.md) | |
| 4 | **La lista de personas** con su perfil, los clientes y los proyectos activos | Líder de servicios | Cada persona entra con su propia cuenta | |
| 5 | **El logo**, los datos de la empresa y los códigos vigentes de los formatos (código, versión y fecha) del sistema de gestión | Calidad | Salen en todos los documentos | |
| 6 | **El número de remisión** en que van el día del arranque | Almacén | Para seguir la numeración del papel. Una vez fijado, no se puede devolver | |
| 7 | **Autorización para tratar datos personales** (Ley 1581): nombres, firmas y, si se usa, la cédula | Gerencia y quien lleve lo legal | El sistema guarda firmas de personas | |
| 8 | **Dónde se guarda la copia semanal** fuera de DigitalOcean, quién la hace y **quién custodia la clave** | Tecnología | Sin la clave, una copia no se puede abrir, ni siquiera por nosotros | |
| 9 | **Fechas** para probar, capacitar y firmar el acta, y qué técnicos hacen el piloto | Líder de servicios | Con eso cerramos la entrega | |

## 2. Preguntas sobre cómo trabajan

El sistema ya funciona con la opción de la columna «Hoy». Si les sirve, basta con decir que sí.

### ¿Qué es el «número de servicio»? (P10)

¿Es de cada solicitud o es el mismo para todo el proyecto?

- **Hoy:** lo escribe quien pide, en cada solicitud, y es opcional.
- **Recomendamos:** si es siempre el mismo por proyecto, que se guarde en el proyecto y se llene solo. Así nadie lo escribe mal.

### Si almacén cierra un pedido al que le falta material, ¿debe escribir el motivo? (AUD-37)

- **Hoy:** si marca una remisión como «la última» y queda algo sin enviar, el sistema muestra qué falta y lo deja escrito en la bitácora. No pide motivo. Sí lo pide cuando se cierra sin hacer otra remisión.
- **Recomendamos:** pedirlo en los dos casos. Quien pidió va a preguntar por qué no le llegó.

### ¿Almacén puede cambiar la unidad de un elemento? (AUD-40)

El documento de requerimientos dice que almacén puede modificar «materiales, cantidades y unidades».

- **Hoy:** cambia materiales y cantidades. La unidad es la del catálogo.
- **Recomendamos:** dejarlo así. Si alguien pide 100 metros y se envía «1 rollo», no se puede saber qué falta. Si un material se maneja de dos formas, se crean dos elementos.

### ¿Se puede corregir una remisión que ya se recibió con novedades? (AUD-49)

- **Hoy:** sí. Se crea una versión nueva con motivo; lo que se firmó se conserva y el documento aclara qué versión tiene la firma.
- **Recomendamos:** dejarlo así.

### Si se anula la última remisión de un pedido, ¿el pedido se vuelve a abrir? (#44)

- **Hoy:** no. Queda como completo aunque el material no haya salido. La pantalla lo advierte. Para enviarlo hay que hacer otra solicitud.
- **Recomendamos:** que se vuelva a abrir solo, para que almacén pueda preparar otra remisión.

### Y si ese pedido ya no se necesita, ¿se puede cancelar? (R1)

Pasa cuando se anula la única remisión de un pedido que no se alcanzó a completar.

- **Hoy:** almacén puede preparar otra remisión, pero si el material ya no hace falta nadie puede cancelar ni cerrar el pedido. Queda abierto para siempre.
- **Recomendamos:** permitir cancelarlo, escribiendo el motivo, cuando no tenga ninguna remisión vigente.

### ¿Qué pasa si se corrige a menos una remisión ya recibida? (R2)

Va con las dos preguntas anteriores (AUD-49 y #44). Ejemplo: se pidieron 10, se recibieron 10 y el pedido quedó completo; después se corrige la remisión a 8.

- **Hoy:** el pedido sigue como completo y los 2 que faltan no se pueden enviar. Hay que hacer otra solicitud.
- **Recomendamos:** que el pedido se vuelva a abrir por lo que falta, igual que al anular la última remisión.

### ¿Se acepta una solicitud sin tipo, o con una fecha que ya pasó? (R3)

- **Hoy:** sí, las dos cosas. En la prueba se aceptó una con fecha de 2020.
- **Recomendamos:** exigir al menos un tipo (material, herramienta…) y una fecha de hoy en adelante. Si se hizo sin señal, cuenta el día en que se escribió en el celular, no el día en que llegó.

### ¿El sistema debe avisar si se envía más de lo pedido o se recibe más de lo enviado? (R4)

- **Hoy:** lo acepta sin decir nada.
- **Recomendamos:** avisar y dejar seguir. A veces es a propósito, como un rollo completo, pero también puede ser un número mal escrito.

### Si la directora no está de acuerdo con una solicitud que espera su firma, ¿qué puede hacer? (R5)

- **Hoy:** solo puede firmarla. Si no está de acuerdo, le avisa a la líder y ella la cancela.
- **Recomendamos:** que pueda devolverla con un comentario, como la líder.

### ¿La líder o almacén deben poder pedir a nombre de un técnico? (R6)

- **Hoy:** no. Solo el operativo crea solicitudes, y quedan a su nombre.
- **Recomendamos:** dejarlo así en el piloto. Si muchos pedidos siguen llegando por teléfono o WhatsApp, permitirlo a la líder y que quede escrito quién lo pidió y quién lo registró.

### Tablero de la directora: ¿le sirve así? (D32)

El equipo agregó una pantalla para doña Diana con lo que espera su firma, lo que está atascado, lo que va en camino y lo que llegó mal.

- **Hoy:** algo está «atascado» si lleva 3 días sin cambiar de estado. Solo lo ve el director operativo. No tiene datos por persona, costos ni inventario.
- **Queremos saber:** ¿los 3 días le sirven?, ¿le falta algún dato?, ¿la líder también debería verlo?
- **Recomendamos:** empezar así y ajustarlo después de dos semanas de uso.

### ¿El administrador puede ver las firmas, sin poder firmar? (Q6)

- **Hoy:** sí, las ve y no firma autorizaciones.
- **Recomendamos:** dejarlo así.

### ¿Se va a usar la cédula? (D31)

- **Hoy:** es un campo opcional. Solo lo ve quien administra usuarios.
- **Recomendamos:** no llenarlo si no tiene un uso claro. La ley pide guardar solo lo necesario.

**Y otra más:** la primera versión de prueba podía guardar cédulas y firmas de empleados. Producción arranca con una base nueva, sin nada de eso. Si alguna copia de prueba tuvo datos reales, recomendamos borrarla; díganos si necesitan conservar algo antes (#209).

### Cuando exista la cuenta: ¿quién se encarga de la limpieza diaria? (#251)

El sistema guarda datos de paso para no repetir un envío cuando se va la señal, y avisos que ya se leyeron. Una limpieza borra los primeros a los 30 días y los segundos a los 90. **No toca solicitudes, remisiones, firmas, documentos ni el historial de cambios.**

- **Hoy:** la limpieza existe, pero nada la enciende sola. Si no se hace, no falla nada ni se pierde nada: la base de datos crece un poco más de la cuenta.
- **Recomendamos:** que la dejemos programada al instalar. Si DigitalOcean no lo permite, que Tecnología la corra una vez al mes, junto con la copia de seguridad. Es un solo comando y está en el manual técnico.

## 3. Lo que ILUX debe saber antes de decir que sí

- **Sin señal** se puede pedir y recibir. Aprobar, despachar y administrar necesitan señal.
- **El celular guarda** el catálogo, los proyectos y las remisiones en camino, para trabajar sin señal. Al cerrar sesión se borra. Si alguien pierde el celular, hay que desactivar su usuario ese mismo día.
- **No hay correos.** Los avisos llegan dentro de la aplicación y quien olvida la clave se la pide a la líder o al administrador.
- **No hay inventario, precios ni conexión con SAG** en esta versión.
- **Con 50 personas a la vez** la aplicación no falló en las pruebas. Si todas trabajan al mismo tiempo, una pantalla puede tardar unos 4 segundos en actualizarse. Falta repetir la prueba en el servidor definitivo.

## Respuestas

| Pregunta | Respuesta de ILUX | Quién | Fecha |
|---|---|---|---|
| Número de servicio (P10) | | | |
| Motivo al cerrar con faltantes (AUD-37) | | | |
| Cambiar la unidad (AUD-40) | | | |
| Corregir una recibida con novedades (AUD-49) | | | |
| Reabrir al anular la última (#44) | | | |
| Cancelar un pedido sin remisión vigente (R1) | | | |
| Corregir a menos una recibida (R2) | | | |
| Exigir tipo y fecha de hoy en adelante (R3) | | | |
| Avisar si hay de más (R4) | | | |
| Que la directora pueda devolver (R5) | | | |
| Pedir a nombre de un técnico (R6) | | | |
| Tablero: 3 días, datos que falten y si lo ve la líder (D32) | | | |
| Administrador ve firmas (Q6) | | | |
| Cédula (D31) | | | |
| Quién corre la limpieza (#251) | | | |

Cada respuesta se anota en [`decisiones.md`](../decisiones.md) antes de cambiar el sistema.
