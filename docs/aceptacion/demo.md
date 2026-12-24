# Guion de la demo

El flujo completo, de la obra a la obra, en unos 20 minutos. Muestra lo que le importa a cada persona, no todas las pantallas.

## Preparar, el día antes

- [ ] El entorno de pruebas con la empresa configurada y datos inventados. En un computador: `python manage.py datos_sinteticos` sobre una base vacía.
- [ ] Cinco usuarios, uno por perfil, con la clave ya cambiada.
- [ ] Un computador con proyector para líder, director y almacén, cada uno en su ventana.
- [ ] Un celular para el operativo, con la app instalada y la sesión abierta con señal.
- [ ] Una impresora, o una segunda pantalla para mostrar el QR.
- [ ] Hacer el recorrido completo una vez.

## El recorrido

| Min | Quién | Qué se muestra | Qué se dice |
|---|---|---|---|
| 0–2 | — | La pantalla de inicio con el logo de ILUX | «Vamos a pedir material desde la obra y a recibirlo con una firma, sin papel» |
| 2–5 | Operativo, celular | **En modo avión**, crea una solicitud con tres elementos y la envía | «No hay señal. Queda como Provisional» |
| 5–6 | Operativo | Quita el modo avión. La solicitud recibe su número y **aparece sola en la pantalla de la líder** | «Nadie recargó nada» |
| 6–9 | Líder | Cambia una cantidad y aprueba sin firmar | «Queda registrado qué cambió y quién» |
| 9–10 | Director | Firma | «Con una firma basta» |
| 10–14 | Almacén | Prepara, envía solo una parte, genera la remisión, muestra el PDF y la despacha | «La solicitud original no se toca. La app sabe qué falta» |
| 14–17 | Operativo, celular | Escanea el QR impreso, marca una novedad, escribe cuánto llegó y firma | «Se firma aunque falte algo. La novedad queda escrita» |
| 17–19 | Almacén y líder | La remisión aparece recibida con novedades. Se abre el soporte y después la bitácora | «Esto es lo que antes se perdía en el papel» |
| 19–20 | Administrador | Gestión: usuarios, catálogo y empresa | «ILUX lo maneja sin depender de nosotros» |

## Si algo falla

- **La cámara no abre:** pega el enlace del QR en «O pega aquí el enlace del QR».
- **El aviso en vivo no llega:** recarga. Lo guardado es lo mismo.
- **Se cae el internet del sitio:** sigue con el celular en modo avión. Es parte de la demo.

## Preguntas que van a salir

| Pregunta | Respuesta |
|---|---|
| ¿Descuenta inventario? | No. El SCM no maneja existencias ni precios. Es una decisión de ILUX |
| ¿Se conecta con SAG? | En esta versión, no |
| ¿El conductor necesita usuario? | No. Su nombre se escribe en la remisión |
| ¿Y si alguien pierde el celular? | Se desactiva su usuario y su sesión se cierra en el acto |
| ¿Cuánto tiempo sin señal aguanta? | Lo hecho sin señal se conserva en el celular hasta que vuelva, mientras no se cierre la sesión ni se borren los datos del navegador |
