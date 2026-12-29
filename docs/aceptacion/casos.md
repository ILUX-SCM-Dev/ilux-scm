# Casos de aceptación

Cómo usarlos y qué significa la columna **Equipo**: [README](README.md). Las reglas citadas (D…) están en [`decisiones.md`](../decisiones.md).

En **ILUX** marca ✔ si cumple o ✘ si no cumple. Anota las observaciones al final.

## A. Entrar y permisos · todos

| N.º | Haz esto | Debe pasar | Equipo | ILUX |
|---|---|---|---|---|
| A1 | Entra con un usuario nuevo y su clave temporal | Pide crear una contraseña propia antes de dejar hacer nada. No acepta una corta, una de solo números ni una que sea solo su nombre o usuario; con el nombre y algo más, sí (D33). Al terminar entra directo | S | ☐ |
| A2 | Escribe mal la clave 5 veces y después bien | Queda bloqueado 15 minutos, aun con la clave correcta (D26) | S | ☐ |
| A3 | Con una persona trabajando, el administrador la desactiva | Se le cierra la sesión en su siguiente acción (D19) | S | ☐ |
| A4 | Entra con cada perfil. Con el operativo, escribe a mano la dirección de Gestión o de la Bitácora | Cada perfil ve solo su menú. El operativo no entra | P y S | ☐ |

## B. Pedir · operativo

| N.º | Haz esto | Debe pasar | Equipo | ILUX |
|---|---|---|---|---|
| B1 | Crea una solicitud y elige el proyecto | El cliente se llena solo. Se pueden marcar varios tipos. No hay precios en ninguna parte (D1, D21) | P y S | ☐ |
| B2 | Guarda un borrador, sal y vuelve otro día | Sigue ahí, sin número (D8) | S | ☐ |
| B3 | Envía dos solicitudes | Reciben números seguidos, como SOL-2027-0001 y 0002 | P y S | ☐ |
| B4 | Pide 12,5 metros de cable y luego 1,5 tableros | Acepta los metros y rechaza el medio tablero | P y S | ☐ |
| B5 | Busca por su número la solicitud de otro operativo | No aparece (D1) | S | ☐ |
| B6 | Corrige y reenvía una devuelta | Conserva el mismo número | S | ☐ |
| B7 | Cancela una solicitud sin firmar y crea otra | Pide el motivo. La nueva no reutiliza el número (D7). Una ya autorizada no la puede cancelar el operativo | S | ☐ |
| B8 | Abre una solicitud tuya que ya se despachó | Ves su remisión, el estado, quién la lleva y el PDF, sin botones para cambiarla. Las de otra persona no se abren (D1) | P y S | ☐ |

## C. Revisar y firmar · líder y director

| N.º | Haz esto | Debe pasar | Equipo | ILUX |
|---|---|---|---|---|
| C1 | La líder cambia una cantidad en una solicitud en revisión | Se guarda. En la bitácora quedan la cantidad anterior y la nueva (D26) | P y S | ☐ |
| C2 | Un operativo o almacén intenta aprobar | No puede | S | ☐ |
| C3 | La líder aprueba y firma | Pasa directo a almacén (D2) | P y S | ☐ |
| C4 | La líder aprueba sin firmar y firma el director | Queda pendiente de firma, y la solicitud dice que falta la firma y que almacén todavía no la ve. Al firmar el director, pasa a almacén (D2, D3) | P y S | ☐ |
| C5 | Aprueba una solicitud con la casilla Cotización | No llega a almacén hasta marcar la aprobación del cliente (D2) | S | ☐ |
| C6 | Dos personas abren la misma solicitud. Una la cambia y la otra intenta firmarla | No deja firmar y pide ver lo nuevo | S | ☐ |
| C7 | Abre una solicitud firmada con cada perfil | Solo la líder, el director y el administrador ven la imagen de la firma. A los demás, el PDF les dice quién la autorizó y cuándo. El administrador no puede firmar (D1) | S | ☐ |

## D. Preparar y despachar · almacén

| N.º | Haz esto | Debe pasar | Equipo | ILUX |
|---|---|---|---|---|
| D1 | Con la bandeja abierta, otra persona autoriza una solicitud | Aparece sola, sin recargar. Primero salen las que se necesitan antes (D22) | P y S | ☐ |
| D2 | Prepara un despacho y cambia los elementos | La solicitud original queda igual (D5) | P y S | ☐ |
| D3 | De 10 metros pedidos, envía 6. Después prepara otra | La segunda viene con los 4 que faltan. Al marcarla como última, la solicitud queda Remisionada completamente (D5, D14) | S | ☐ |
| D4 | Genera dos remisiones | Números de cuatro dígitos, seguidos y sin repetir (D9) | P y S | ☐ |
| D5 | Despacha sin conductor y luego con conductor | Sin el nombre no deja (D15) | P y S | ☐ |
| D6 | Modifica una remisión ya despachada | Pide el motivo. Conserva el número y crea la versión 2. El PDF de la versión 1 no cambia (D7) | S | ☐ |
| D7 | Marca «No llegó a la obra» y vuelve a despacharla | Pide el motivo, queda Pendiente de entrega y se puede enviar otra vez (D29) | S | ☐ |
| D8 | Anula una remisión y genera otra | Pide el motivo. Lo que llevaba vuelve a quedar pendiente y el número no se reutiliza (D7) | S | ☐ |
| D9 | Cierra un despacho al que le falta material | Pide el motivo y la solicitud queda cerrada | S | ☐ |
| D10 | Dos personas de almacén editan la misma preparación | A la segunda le avisa que cambió. No se pierde lo de la primera | S | ☐ |
| D11 | La líder cancela una solicitud ya autorizada. En almacén, abre el aviso | Se ve la solicitud con el motivo, sin botones para cambiarla | P y S | ☐ |

## E. Recibir · operativo, en un celular

| N.º | Haz esto | Debe pasar | Equipo | ILUX |
|---|---|---|---|---|
| E1 | Abre la remisión, marca «Todo llegó bien» y firma | Queda Recibida, con el nombre, la fecha y la firma (D16) | P y S | ☐ |
| E2 | Marca un elemento con novedad y contesta «¿Cuánto llegó?» y «¿Qué pasó?» | Cada elemento sale por su nombre, sin código. Deja firmar. Queda Recibida con novedades y el soporte lo dice (P7) | P y S | ☐ |
| E3 | Dos personas abren el mismo QR y las dos firman | Vale la primera. A la segunda le dice quién la recibió y a qué hora (D16) | P y S | ☐ |
| E4 | Abre un QR sin haber entrado, y luego un código inventado | Primero pide ingresar. El inventado dice que no es de una remisión y qué hoja buscar (D26) | S | ☐ |
| E5 | Intenta anular una remisión ya recibida | No deja (D7) | S | ☐ |
| E6 | **Escanea con la cámara un QR impreso** en papel | Abre la remisión. Probar en Android y en iPhone | — | ☐ |
| E7 | Escanea una remisión que almacén no ha marcado como despachada | Dice que almacén todavía no la ha marcado y qué hacer. A almacén le llega un solo aviso, aunque la escaneen varias veces | P y S | ☐ |

## F. Sin señal · operativo, en un celular

Pon el celular en modo avión. Antes entra con señal, para que guarde lo necesario.

| N.º | Haz esto | Debe pasar | Equipo | ILUX |
|---|---|---|---|---|
| F1 | Crea y envía una solicitud sin señal. Luego quita el modo avión | Dice Provisional. Al volver la señal se envía sola, una sola vez, y recibe su número (D11) | P y S | ☐ |
| F2 | Recibe y firma una remisión sin señal. Luego quita el modo avión | Se envía sola y queda recibida una sola vez | P y S | ☐ |
| F3 | Con la líder o almacén, quita la señal | Las pantallas de aprobar, despachar y administrar dicen que requieren conexión | P | ☐ |
| F4 | Firma sin señal una remisión que otra persona ya recibió | Al volver la señal, Pendientes dice por qué no se aceptó | P | ☐ |
| F5 | Con algo pendiente, toca Salir | Avisa que se pierde. Al salir de verdad, el celular no conserva los datos de esa persona | P | ☐ |
| F6 | **Instala la app** en la pantalla de inicio y ábrela en modo avión | Abre y muestra lo guardado. Probar en Android y en iPhone | — | ☐ |
| F7 | Sin señal, abre una remisión y marca un elemento con novedad, sin firmar. Almacén cambia esa remisión. Quita el modo avión | Avisa que almacén la cambió y qué cambió. Lo escrito sigue ahí. Pide revisar y firmar de nuevo | P y S | ☐ |

## G. Avisos en vivo · dos personas a la vez

| N.º | Haz esto | Debe pasar | Equipo | ILUX |
|---|---|---|---|---|
| G1 | La líder deja abierto su panel y un operativo envía una solicitud | Le aparece en segundos, sin recargar (D22) | P | ☐ |
| G2 | La líder devuelve una solicitud mientras el operativo no está conectado | Al entrar, el aviso está en la campana | S | ☐ |

## H. Documentos

| N.º | Haz esto | Debe pasar | Equipo | ILUX |
|---|---|---|---|---|
| H1 | Descarga el PDF de la solicitud, el de la remisión y el soporte de recepción | Son los formatos de ILUX, con logo, QR y columnas E, R, P y D. Sin precios (D10) | P y S | ☐ |
| H2 | Cambia el nombre de un material y descarga una remisión anterior | La remisión anterior sigue igual (D25) | S | ☐ |
| H3 | Descarga el Excel de los tres documentos | Abre bien y tiene lo mismo que el PDF | S | ☐ |
| H4 | En Reportes, elige un mes y un proyecto | El Excel trae solo eso | S | ☐ |

## I. Administrar · administrador y líder

| N.º | Haz esto | Debe pasar | Equipo | ILUX |
|---|---|---|---|---|
| I1 | Crea un usuario, restablece su clave y elimínalo. Con la líder, intenta crear un administrador | Funciona. La líder no puede crear líderes ni administradores. Nadie se desactiva a sí mismo (D19, D30) | P y S | ☐ |
| I2 | Crea un cliente y un proyecto, y elimina el proyecto. Intenta eliminar uno con solicitudes | El nuevo se elimina. El usado no: propone archivarlo (D30) | S | ☐ |
| I3 | Importa un archivo de catálogo | Primero muestra qué va a cambiar, sin guardar. Después de confirmar, los elementos aparecen (D17) | S | ☐ |
| I4 | Cambia el nombre de la empresa y descarga el PDF de una solicitud nueva | Sale el nombre nuevo (D20) | S | ☐ |
| I5 | Fija el próximo número de remisión en uno menor y luego en uno mayor | El menor lo rechaza. Con el mayor, la siguiente remisión lo usa (D7, D9) | S | ☐ |
| I6 | Exporta todos los datos | Descarga un Excel con todo (D19) | S | ☐ |
| I7 | Busca en la bitácora una solicitud e intenta cambiar algo | Se ve quién hizo qué y cuándo. No hay forma de cambiarla (D26) | P y S | ☐ |

## J. Operación · Tecnología de ILUX y el equipo

Se hacen en el entorno de DigitalOcean. J1, J2 y J3 ya se ensayaron en local; los resultados están en [`docs/operacion/`](../operacion/).

| N.º | Haz esto | Debe pasar | Equipo | ILUX |
|---|---|---|---|---|
| J1 | Restaura un respaldo en una base nueva | Todo vuelve completo, con sus firmas y PDF, en menos de 4 horas (D25) | — | ☐ |
| J2 | Corre la prueba de carga | 50 personas a la vez sin errores (D18) | — | ☐ |
| J3 | Corre la revisión de seguridad | Ningún hallazgo alto (D26) | — | ☐ |
| J4 | Apaga un rato el entorno de pruebas | Llega el aviso de monitoreo a Tecnología y al equipo (D24) | — | ☐ |

## K. Tablero · director

| N.º | Haz esto | Debe pasar | Equipo | ILUX |
|---|---|---|---|---|
| K1 | Entra con el director | Lo primero que ve es el tablero, y es la primera opción de su menú (D32) | P | ☐ |
| K2 | Entra con los demás perfiles y escribe a mano la dirección del tablero | No lo ven (D32) | P y S | ☐ |
| K3 | Toca cada cifra | Abre la lista con ese filtro y con el mismo número de resultados (D32) | P y S | ☐ |
| K4 | Con el tablero abierto, otra persona aprueba una solicitud sin firmarla | «Esperan tu firma» sube solo, sin recargar (D22) | P | ☐ |
| K5 | Firma esa solicitud y deja que almacén la prepare, la despache y la reciban con una novedad | La cifra pasa de un estado al siguiente. Al final sale en «Lo último que llegó mal» | P | ☐ |
| K6 | Elige un proyecto, y después cambia el periodo | El proyecto cambia todo el tablero. El periodo solo cambia «En el periodo» | P | ☐ |
| K7 | Abre el tablero sin señal | Avisa que necesita conexión | P | ☐ |

## Observaciones

| Caso | Qué pasó | Solicitud o remisión | Quién | Corregido el |
|---|---|---|---|---|
| | | | | |
| | | | | |
| | | | | |
