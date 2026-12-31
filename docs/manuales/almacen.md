# Manual de almacén

Preparas lo autorizado, generas la remisión con su código QR y registras quién la lleva. Todo esto necesita señal.

## Entrar

Escribe tu usuario y tu contraseña y toca **Ingresar**. La primera vez usas una clave temporal y la app te pide crear la tuya: 10 caracteres o más, que no sean solo números. Puede llevar tu nombre, pero no ser solo tu nombre o tu usuario. Con 5 intentos fallidos el usuario se bloquea 15 minutos.

## Tu bandeja

Al entrar ves las solicitudes autorizadas. **Primero salen las que se necesitan antes.** Las nuevas llegan solas.

Arriba, **Lo que espera por ti** tiene dos cifras. Toca una para ver esas remisiones en el Historial:

- **Remisiones por despachar:** ya las generaste, pero falta escribir quién las lleva y tocar **Despachar**.
- **No llegaron a la obra:** salieron y no se pudieron entregar. Abre cada una para volver a despacharla o anularla.

![Bandeja de almacén con las solicitudes por despachar](img/alm_bandeja.png)

## Despachar un pedido

1. Abre la solicitud y toca **Preparar despacho**.
2. Revisa **Lo que se va a enviar**. Viene con lo que falta por enviar. Puedes cambiar cantidades, quitar o agregar elementos, también con **Escanear código**. **La solicitud original no cambia.**
3. Si cambiaste algo, toca **Guardar cambios**. Si te toca salir antes, al volver tus cambios siguen ahí: elige **Seguir con mis cambios** o **Empezar de nuevo**.

   ![Preparación del despacho: arriba lo que se pidió, abajo lo que se va a enviar](img/alm_preparar.png)

4. Toca **Generar remisión**. Si con esta termina el pedido, deja marcado **Es la última remisión de esta solicitud**. Al generarla recibe su número.

   <img src="img/alm_generar.png" width="480" alt="Diálogo Generar la remisión con la casilla de última remisión">

5. Descarga el **PDF de la remisión** e imprímelo: al final, abajo a la derecha, lleva el código QR que van a escanear en la obra. El de la solicitud no lo tiene.
6. Escribe el nombre del **conductor** y toca **Despachar**.

   ![Remisión generada, con el campo Conductor y el botón Despachar](img/alm_despachar.png)

Desde ese momento la puede recibir cualquier operativo que escanee el QR. Si se te olvida **Despachar** y alguien la escanea en la obra, te llega un aviso: ábrelo y despáchala.

**¿Solo tienes una parte?** Envía lo que hay y no marques la remisión como la última. Después preparas otra con lo que falta: la app lleva la cuenta.

**¿Lo que falta ya no se va a enviar?** Abre la solicitud y toca **Cerrar despacho**. Te pide el motivo y no se puede deshacer.

**¿Preparaste algo por error?** Antes de generarla, toca **Descartar preparación**. No gasta número.

## Corregir una remisión

Ya generada no se edita: se crea una **versión nueva** con el mismo número.

1. En la remisión, toca **Modificar (versión nueva)**.
2. Cambia los elementos, escribe el motivo y toca **Guardar versión nueva**. Si sales antes, al volver sigue lo que ibas cambiando.
3. Imprime el PDF nuevo y reemplaza el que lleva el conductor.

La versión anterior y su firma se conservan. Quien pidió recibe el aviso.

## Si no llegó o ya no va

| Botón | Cuándo |
|---|---|
| **No llegó a la obra** | Hubo un accidente, nadie la recibió, se devolvió. Sigue contando como enviada. Después la vuelves a despachar, la modificas o la anulas |
| **Anular** | No va. Lo que llevaba vuelve a quedar pendiente. El número no se vuelve a usar |

Las dos piden un motivo. Una remisión ya recibida no se puede anular.

## Ver si llegó

En **Historial** busca por número, solicitud, proyecto, conductor o quien recibió. Al abrirla ves qué llegó, las novedades y el **soporte de recepción** con la firma.

![Historial de remisiones con su estado y quién las recibió](img/alm_historial.png)

Si un estado dice **Recibida con novedades**, ábrela: alguna cantidad no coincide o algo llegó mal.

## Reportes

**Reportes** descarga en Excel las solicitudes y remisiones de las fechas, el proyecto o el estado que elijas.

## Si algo no funciona

| Pasa esto | Haz esto |
|---|---|
| Dice que otra persona cambió la remisión | Toca ver lo nuevo, revisa y repite tu acción. Alguien más la estaba trabajando |
| No aparece la solicitud que buscas | Todavía no está autorizada, o ya se despachó completa. Mírala en Historial |
| El botón está apagado | Revisa si hay señal y si guardaste los cambios |
