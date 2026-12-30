# #56 · Búsqueda y filtros (§14)

Fuentes: requerimientos §14 y §6.6, D1, D11, D12 y la matriz de `diseno/03-permisos.md`. El #56 se divide en #170 (solicitudes) y #171 (remisiones y recepciones).
Respuestas del equipo (23 dic):
- Las recepciones se buscan desde el historial de remisiones, sin pantalla propia.
- El Operativo no tiene lista de remisiones en el #56.
- Un filtro inválido responde 400.
- Los filtros no van en la dirección de la página.
- Consultar no queda en la bitácora.
- Buscar da lo mismo con o sin tildes y con mayúsculas o minúsculas, con señal y sin señal: «estacion» encuentra «Estación» y al revés (AUD-121, #326).

## Parte 1 · Solicitudes (#170)

**Dado** el panel de solicitudes abierto por la Líder, el Director o el Administrador
**Cuando** escribe en «Buscar» un número, un proyecto, un cliente o el nombre de quien pidió
**Entonces** ve las solicitudes que coinciden en todos los estados (el estado queda deshabilitado mientras busca)
**Y** encuentra una solicitud por el cliente que quedó al enviarla, aunque después el proyecto cambie de cliente.

**Dado** el mismo panel
**Cuando** abre «Más filtros» y elige proyecto, cliente o fechas de creación
**Entonces** la lista muestra solo lo que cumple todo, dentro del estado elegido
**Y** las fechas son días de Colombia: una solicitud creada a las 10 p. m. del 9 de enero es del 9
**Y** si nada coincide dice «No hay solicitudes con esos filtros.»

**Dado** la bandeja de almacén
**Cuando** Almacén busca o elige un proyecto
**Entonces** la lista se acota sin salir de lo que muestra la bandeja (autorizadas y en despacho).

**Dado** Mis solicitudes
**Cuando** el Operativo elige un estado («Por terminar o corregir», «En revisión o por autorizar», «Autorizadas o en despacho», «Remisionadas» o «Canceladas»)
**Entonces** ve solo las suyas en ese estado
**Y** sin señal el mismo filtro se aplica a lo descargado en el celular (D11).

**Dado** cualquier perfil
**Cuando** filtra o busca
**Entonces** nunca ve más de lo que ya podía ver: el Operativo solo las suyas, Almacén desde Autorizada, y nadie el borrador de otro (D12).

**Dado** un filtro que no vale (un proyecto que no es un número, un estado que no existe, una fecha mal escrita o una fecha final anterior a la inicial)
**Cuando** se pide la lista
**Entonces** la API responde 400 `validacion` con el campo que falló, nunca un error 500 ni una lista vacía que no explica nada.

**Dado** el panel o la bandeja sin señal
**Entonces** la pantalla avisa que requiere conexión (D11).

Las listas de proyecto y cliente traen los vigentes; uno archivado se encuentra escribiéndolo en «Buscar».

## Parte 2 · Remisiones y recepciones (#171)

Respuestas del equipo (23 dic): la fecha de recepción es la de la firma en el celular o, si no la trae, la de llegada al servidor (la misma regla del PDF, el soporte y el Excel); la tabla del historial muestra quién recibió y cuándo.

**Dado** el historial de remisiones abierto por Almacén, la Líder, el Director o el Administrador
**Cuando** escribe en «Buscar» el nombre de un cliente o de quien recibió
**Entonces** ve las remisiones que coinciden, además de lo que ya encontraba (número, solicitud, proyecto, conductor).

**Dado** el mismo historial
**Cuando** abre «Más filtros» y elige cliente, «Recibió» o «Recibida desde / hasta»
**Entonces** ve solo las remisiones de ese cliente, recibidas por esa persona o en esos días
**Y** una recepción firmada sin señal a las 11:30 p. m. del 6 de enero y subida dos días después cuenta el 6
**Y** las que tienen novedades se siguen encontrando con el estado «Recibidas con novedades».

**Dado** el historial
**Entonces** cada fila dice quién la recibió y cuándo, o «—» si todavía no se recibe.

**Dado** un filtro que no vale (un estado que no existe, un receptor que no es un número, una fecha mal escrita o una fecha final anterior a la inicial)
**Cuando** se pide el listado
**Entonces** la API responde 400 `validacion` con el campo que falló.

**Dado** un Operativo
**Cuando** pide el listado de remisiones
**Entonces** recibe 403, como antes: las ve en cada solicitud y al escanear el QR (D12, D16).

**Dado** el historial sin señal
**Entonces** la pantalla avisa que requiere conexión (D11). Antes del #171 no lo avisaba: la ruta no estaba dentro de `RequiereConexion`.

