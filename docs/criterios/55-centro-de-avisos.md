# #55 · Centro de avisos (§13)

Fuentes: requerimientos §13, D11, D22 y «Notificaciones guardadas» en `diseno/04-api-y-eventos.md` (#66).
Respuestas del equipo (23 dic):
- La recepción con novedades es otro tipo de aviso (`remision.recibida_novedades`).
- «El cliente aprobó la cotización» le llega solo a quien hizo la solicitud. El director ya recibe «pendiente de firma».
- Al volver la señal sale un mensaje con cuántos avisos llegaron.
- La bandeja no tiene entrada propia en el menú: se entra desde la campana.
- Marcar como leído no queda en la bitácora.
- La bandeja requiere conexión.

**Dado** una persona con más de 50 avisos
**Cuando** abre «Ver todos los avisos» en la campana
**Entonces** ve la pantalla «Avisos» con los sin leer, del más nuevo al más viejo, de a 50, con «Cargar más» para el resto
**Y** en «Todos» ve también los leídos
**Y** nunca ve los avisos de otra persona.

**Dado** un aviso en la bandeja
**Cuando** lo abre
**Entonces** queda leído (también baja el contador de la campana) y la lleva al mismo lugar que la campana: la solicitud, si su perfil puede verla.

**Dado** avisos sin leer
**Cuando** pulsa «Marcar todos como leídos»
**Entonces** quedan leídos en la bandeja y en la campana.

**Dado** la bandeja abierta
**Cuando** llega un aviso en vivo dirigido a esa persona, o vuelve la señal
**Entonces** la lista se vuelve a pedir a la API (D22). Un aviso que solo refresca (`*.cambio`) no la vuelve a pedir.

**Dado** una remisión despachada
**Cuando** un Operativo la recibe sin novedades
**Entonces** el solicitante, Almacén y la Líder ven en la campana «Se recibió una remisión en la obra · SOL-…»
**Y** si hubo alguna novedad ven «Se recibió una remisión con novedades · SOL-…».

**Dado** una solicitud pendiente de aprobación del cliente
**Cuando** se marca la aprobación del cliente
**Entonces** quien hizo la solicitud ve «El cliente aprobó la cotización · SOL-…».

**Dado** una persona con la app abierta que pierde la señal
**Cuando** vuelve la señal y le llegaron avisos sin leer mientras tanto
**Entonces** ve «Mientras no tenías señal llegaron N avisos. Míralos en la campana.»
**Y** al entrar o abrir la app por primera vez ese mensaje no sale (lo que ya había no llegó sin señal).

**Dado** la bandeja sin señal
**Cuando** la persona la abre
**Entonces** la pantalla avisa que requiere conexión (D11).

**Dado** cualquier aviso que se publique desde solicitudes, remisiones o recepción
**Entonces** tiene un texto en la campana. Una prueba lo revisa, para que ningún aviso nuevo salga sin texto.
