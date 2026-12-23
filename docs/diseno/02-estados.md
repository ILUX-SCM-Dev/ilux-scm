# 02 · Estados

Los cambios de estado viven **solo** en la capa de servicios (`solicitudes/servicios.py`, `remisiones/despacho.py`, `recepcion/servicios.py`, D23). Cada transición: revisa el perfil, revisa el estado actual y la `version`, guarda, escribe en la bitácora y publica su aviso después del commit (D22). Ninguna vista ni serializer cambia `estado` directamente.

## Solicitud (§10.1 + Cancelada)

```mermaid
stateDiagram-v2
    [*] --> EnElaboracion: crear (también sin señal)
    EnElaboracion --> EnRevision: enviar (número SOL)
    EnRevision --> Devuelta: devolver con comentario
    Devuelta --> EnRevision: reenviar
    EnRevision --> PendienteAprobacionCliente: aprobar revisión, con Cotización
    EnRevision --> PendienteAutorizacion: aprobar revisión, sin Cotización
    EnRevision --> Autorizada: aprobar y firmar (Q2), sin Cotización
    PendienteAprobacionCliente --> PendienteAutorizacion: marcar aprobación del cliente, sin firma
    PendienteAprobacionCliente --> Autorizada: marcar aprobación del cliente, ya firmada
    PendienteAutorizacion --> Autorizada: firma de la líder o de Diana (D2)
    Autorizada --> EnProcesoDespacho: almacén crea la primera remisión
    EnProcesoDespacho --> RemisionadaCompletamente: se genera la remisión marcada como última (D5)
    EnElaboracion --> Cancelada
    EnRevision --> Cancelada
    Devuelta --> Cancelada
    PendienteAprobacionCliente --> Cancelada
    PendienteAutorizacion --> Cancelada
    Autorizada --> Cancelada
    RemisionadaCompletamente --> [*]
    Cancelada --> [*]
```

| Transición | Quién | Condición | Aviso en vivo (D22) |
|---|---|---|---|
| crear / editar borrador | Operativo (el solicitante) | Estado En elaboración o Devuelta | — |
| enviar / reenviar | Solicitante | Con señal; al menos un elemento y un proyecto activo; se asigna `SOL-AAAA-NNNN` la primera vez | `solicitud.enviada` → LIDER, DIRECTOR |
| modificar en revisión | Líder | En revisión; cada cambio a la bitácora | — |
| devolver | Líder | Comentario obligatorio | `solicitud.devuelta` → solicitante |
| aprobar revisión | Líder | Pasa a aprobación del cliente si tiene Cotización y la opción está activa en la configuración (D20); si no, a Pendiente de autorización | `solicitud.pendiente_autorizacion` → DIRECTOR (solo si queda pendiente) |
| marcar aprobación del cliente | Líder | Pendiente de aprobación del cliente. Si la líder ya la había firmado al aprobar la revisión, pasa a Autorizada; si no, a Pendiente de autorización | Siempre `solicitud.cotizacion_aprobada` → solicitante (#55). Si ya estaba firmada, además `solicitud.autorizada` → ALMACEN y `solicitud.autorizada_solicitante` → solicitante (#174); si no, `solicitud.pendiente_autorizacion` → DIRECTOR |
| firmar | Líder o Director | Pendiente de autorización (o En revisión con "aprobar y firmar"); con una firma basta (D2) | `solicitud.autorizada` → ALMACEN · `solicitud.autorizada_solicitante` → solicitante (#174) |
| primera remisión | Sistema (al crear almacén la remisión en preparación) | Autorizada | `solicitud.en_despacho` → solicitante |
| remisionada completamente | Sistema (al generar la remisión marcada como última) | En proceso de despacho | `solicitud.remisionada` → solicitante, LIDER |
| cancelar | Solicitante antes de cualquier autorización; Líder o Admin hasta Autorizada sin remisiones generadas (Q3) | Motivo obligatorio; el número no se reutiliza (D7) | `solicitud.cancelada` → solicitante, LIDER, y ALMACEN si estaba autorizada |

Reglas fijas:
- Un borrador puede quedarse así indefinidamente (D8) y puede estar incompleto.
- Desde que se envía, toda transición vuelve a exigir proyecto, fecha requerida y al menos un elemento (`requisitos()` en `solicitudes/servicios.py`, AUD-05). La líder no puede dejarla sin elementos en la revisión: para anularla, la cancela. La validación va antes de guardar la firma, así un rechazo no deja firma, aviso ni cambios.
- Si a quien hizo la solicitud le cambian el perfil y deja de ser operativo, ya no la edita, envía ni cancela; la líder o el administrador sí pueden cancelarla.
- La solicitud original no cambia cuando almacén prepara el despacho (§7.2): almacén trabaja sobre la remisión.
- "Las firmas solo aparecen en la vista de la líder y del director" (D1). La matriz de [03](03-permisos.md) suma al administrador (ve y configura todo, pero no firma: Q6, pendiente de confirmar con ILUX). La API, la pantalla y el PDF siguen esa matriz: la imagen solo para LIDER, DIRECTOR y ADMIN.
- **Lo que se firma (AUD-15, AUD-16).** Toda acción manda la `version` que vio la persona; si la solicitud cambió, el servidor responde 409 y la pantalla no reintenta con otra versión. Al firmar se guarda en `Autorizacion` la foto del contenido (`contenido`: elementos con código, nombre y unidad, proyecto, cliente y datos operativos), su huella `contenido_sha256` (también en la bitácora) y `version_firmada`. El PDF y el Excel de una solicitud firmada salen de esa foto: un cambio posterior del catálogo o del proyecto no cambia el documento. Las firmas anteriores a este cambio no tienen foto y sus documentos dicen que usan los datos actuales. `Solicitud.original` sigue siendo lo que envió el solicitante (antes de la revisión).

### Contrato con la etapa 3 (remisiones, AUD-23)

Funciones ya implementadas en `solicitudes/servicios.py` que la etapa 3 debe usar tal cual:

- `iniciar_despacho(sol, usuario)`: Autorizada → En proceso de despacho. **Se llama dentro de la misma transacción que crea la primera remisión y antes de crearla.** Bloquea la fila de la solicitud (`select_for_update`). Si la solicitud ya está En proceso de despacho no hace nada, así que la segunda remisión puede llamarla igual. En cualquier otro estado lanza `EstadoInvalido` (409) y la remisión no se crea.
- `marcar_remisionada(sol, usuario)`: En proceso de despacho → Remisionada completamente. Se llama en la transacción que genera la remisión marcada como última.
- `cancelar()` toma el mismo bloqueo. Si una cancelación y la primera remisión llegan a la vez, se ordenan: si gana la cancelación, `iniciar_despacho` encuentra Cancelada y falla; si gana el despacho, la cancelación encuentra En proceso de despacho (no cancelable, Q3) o una versión vieja y falla. Nunca quedan las dos (prueba `CancelarContraPrimeraRemisionTests` con PostgreSQL real).
- `acciones()` no ofrece cancelar desde En proceso de despacho. Una preparación ya cuenta como despacho (#40): para cancelar, almacén primero la descarta y la solicitud vuelve a Autorizada.

## Remisión (cierra la propuesta de `docs/decisiones.md` con D29)

```mermaid
stateDiagram-v2
    [*] --> EnPreparacion: almacén crea desde una solicitud autorizada
    EnPreparacion --> Generada: generar (número, QR y PDF)
    EnPreparacion --> [*]: descartar (sin número, no queda nada)
    Generada --> Despachada: despachar con nombre del conductor
    Despachada --> Recibida: firma sin novedades
    Despachada --> RecibidaConNovedades: firma con alguna novedad
    Despachada --> PendienteEntrega: no llegó, con motivo (D29)
    PendienteEntrega --> Despachada: volver a despachar (Q4)
    PendienteEntrega --> Recibida: aparece y se recibe (Q4)
    PendienteEntrega --> RecibidaConNovedades
    Generada --> Anulada: con motivo (D7)
    Despachada --> Anulada: con motivo (D7)
    PendienteEntrega --> Anulada: con motivo (D7)
    Recibida --> [*]
    RecibidaConNovedades --> [*]
    Anulada --> [*]
```

| Transición | Quién | Condición | Aviso en vivo |
|---|---|---|---|
| crear en preparación | Almacén | Solicitud Autorizada o En proceso de despacho; manual en cualquier día, siempre ligada a una solicitud (D14, P3). Una sola preparación abierta por solicitud: si ya hay una, se sigue en esa. La solicitud pasa a En proceso de despacho en la misma transacción (#40) y sube su versión (AUD-38) | `remision.cambio` → ALMACEN (refresco; la bandeja muestra quién está preparando); `solicitud.cambio` |
| editar preparación | Almacén | En preparación; sin justificar (D5); con `version` | `remision.cambio` → ALMACEN (refresco) |
| descartar preparación | Almacén | En preparación (no tiene número), con la `version` que se vio al abrir el diálogo (AUD-35). Si la solicitud se queda sin remisiones, vuelve a Autorizada; si no, sube su versión (AUD-38) | `remision.cambio` → ALMACEN; `solicitud.cambio` |
| generar | Almacén | Con señal; al menos un elemento; marca si es la última (D5); número de la serie de remisiones (D9, la misma del prototipo: no se repiten). Hereda proyecto y cliente de la solicitud (D21). Guarda la columna P (lo que sigue faltando) como foto. Si es la última, la solicitud pasa a Remisionada. Con `remision_manual` apagado en la configuración, una solicitud admite una sola remisión (D14), también si se apagó con la preparación abierta (AUD-42). Se vuelve a revisar que cada cantidad sea entera si su unidad ya no admite decimales (AUD-42). Guarda la foto comercial de la versión (AUD-36). Si es la última y queda saldo, ese saldo queda en la bitácora (`quedo_pendiente`, AUD-37); si no es la última, sube la versión de la solicitud (AUD-38) | `remision.generada` → solicitante (en su campana, lleva a la solicitud); `remision.cambio` → ALMACEN; `solicitud.cambio` |
| cerrar el despacho (solicitud → Remisionada) | Almacén | Solicitud En proceso de despacho con al menos una remisión generada y ninguna preparación abierta. Si falta algo, motivo obligatorio; el saldo que quedó va a la bitácora (#42). La `version` de la solicitud protege también el saldo: preparar, descartar y generar la suben, así que un cierre confirmado sobre un saldo viejo choca (409, AUD-38) | `solicitud.remisionada` → solicitante y LIDER |
| despachar | Almacén | Con señal (D11). Generada; conductor obligatorio, texto libre, solo el nombre (D15, P5), con sugerencias de los nombres ya usados sin obligar a elegir. Sin asignación (D16). El nombre queda en la remisión y en la bitácora (#43). No cambia el saldo: no sube la versión de la solicitud, pero sí avisa (`solicitud.cambio`) para que el detalle abierto se actualice (AUD-38) | `remision.despachada` → solicitante (en su campana, lleva a la solicitud); `remision.cambio` → ALMACEN y OPERATIVO (cualquiera puede recibirla, P2) |
| recibir | Operativo/Ingeniería que escanea (D16, Q5) | Despachada o Pendiente de entrega; la primera firma gana (P2); también sin señal. Cada elemento se confirma: recibido o con novedad (descripción y cantidad real, columna R, P7). La firma queda ligada al usuario con sesión. Con alguna novedad: Recibida con novedades (#48–#50) | `remision.recibida` → ALMACEN, LIDER, solicitante |
| pendiente de entrega | Almacén o Líder | Despachada; motivo obligatorio (D29). Sigue sumando al saldo (propuesta: el material salió de bodega). Desde ahí se vuelve a despachar con conductor (Q4, propuesta; la bitácora guarda el conductor anterior), se modifica o se anula (#44) | `remision.pendiente_entrega` → ALMACEN, LIDER, solicitante |
| modificar (versión nueva) | Almacén | Generada en adelante, sin Anulada; motivo obligatorio; la versión anterior, su PDF y la recepción quedan intactos (D7). No puede quedar vacía (para eso se anula) ni igual a la vigente. Recalcula la columna P de la versión nueva y guarda su foto; sube la versión de la solicitud. Si con el cambio vuelve a faltar algo en una solicitud Remisionada, **no se reabre** (pendiente con ILUX) (#44) | `remision.modificada` → receptor (si ya se recibió) y solicitante |
| anular | Almacén, Líder o Administrador (`remision.anular`) | Generada, Despachada o Pendiente de entrega; motivo obligatorio; el número no se reutiliza. Deja de sumar al saldo. Si era la última de una solicitud Remisionada, la solicitud **sigue Remisionada** (pendiente con ILUX); la pantalla lo advierte (#44) | `remision.anulada` → solicitante, ALMACEN |

Recepción ≠ estado propio: es la tabla `Recepcion` (ver [01](01-modelo-de-datos.md)). El estado de la remisión pasa a Recibida o Recibida con novedades en la misma transacción en que se guarda la recepción.

## Versiones de la remisión: invariantes y matriz para el #44 (auditoría 4)

Invariantes que ya cumple el código y prueban `remisiones/tests_auditoria4.py` (AUD-41):

1. Cada remisión suma al saldo **una sola vez**, con su versión `vigente` (única por remisión, la base lo impide).
2. Una versión sustituida no vuelve a sumarse; se conserva tal cual con sus elementos, su columna P y su foto.
3. La columna P de una versión es una foto: no cambia aunque después haya otras remisiones o versiones.
4. Las cantidades conservan dos decimales en todo el cálculo.
5. Lo que almacén agrega sin pedido (sustitución o adicional) sale en el saldo con pedido 0 y no reduce lo pendiente de otro material.
6. El conteo de elementos de la lista es el de la versión vigente.
7. Un número de remisión usado no se reutiliza (anular no lo libera; la serie bloquea su fila).
8. Las firmas de recepción (#48) deberán apuntar a una versión, no a la remisión, para quedar con lo que se firmó.

Matriz del #44 (implementada en el #44 salvo lo marcado **pendiente**, que se dejó en la opción conservadora: la solicitud no cambia de estado sola):

| Escenario | Quién | Estado inicial → final | Motivo | Saldo | Solicitud | Versiones | Aviso | Firmas | Decisión |
|---|---|---|---|---|---|---|---|---|---|
| Modificar una generada | Almacén | Generada → Generada | Obligatorio | Cuenta la versión nueva | Sube versión; si era la última y vuelve a faltar algo, sigue Remisionada (**pendiente**) | v(n+1) vigente; v(n) se conserva con su foto | `remision.modificada` → solicitante | No hay | D7 aprobada |
| Modificar una despachada | Almacén | Despachada → Despachada | Obligatorio | Igual | Igual | Igual; el conductor se conserva | `remision.modificada` → solicitante | No hay | D7 aprobada |
| Modificar una recibida | Almacén | Recibida (con novedades) → igual | Obligatorio | Igual | Igual | La firma queda ligada a la versión firmada | `remision.modificada` → receptor y solicitante | La firma no pasa a la versión nueva | D7 aprobada |
| Anular antes de despachar | Almacén o Líder | Generada → Anulada | Obligatorio | Deja de sumar | Si era la última: ¿vuelve a En proceso de despacho? (**pendiente**) | Se conservan todas | `remision.anulada` → solicitante, ALMACEN | No hay | D7 aprobada; efecto en la solicitud pendiente |
| Anular después de despachar | Almacén o Líder | Despachada o Pendiente de entrega → Anulada | Obligatorio | Deja de sumar | Igual que arriba | Igual | Igual | No hay | D7 aprobada |
| Siniestro / no entrega | Almacén o Líder | Despachada → Pendiente de entrega | Obligatorio | Sigue sumando (propuesta: el material salió de bodega) | Sin cambio | Sin versión nueva | `remision.pendiente_entrega` → ALMACEN, LIDER, solicitante | No hay | D29 aprobada; Q4 (volver a despachar o recibir) propuesta |
| Corregir cantidades | Almacén | Como "modificar" | Obligatorio | Cuenta la vigente | Como "modificar" | v(n+1) | Como "modificar" | Como "modificar" | D7 aprobada |
| Quitar un material | Almacén | Como "modificar" | Obligatorio | Vuelve a faltar lo que se quitó | Como "modificar" | v(n+1) sin ese material | Como "modificar" | Como "modificar" | D7 aprobada; ¿se permite dejar la versión vacía? (**pendiente**: propuesta no, para eso se anula) |
| Agregar un material | Almacén | Como "modificar" | Obligatorio | Suma (pedido 0 si no estaba) | Como "modificar" | v(n+1) | Como "modificar" | Como "modificar" | D5/P3 propuesta |
| Modificar la última de una solicitud cerrada | Almacén | Como "modificar" | Obligatorio | Se recalcula | ¿Se reabre la solicitud si vuelve a faltar? (**pendiente**; propuesta: no se reabre, se prepara otra solo si ILUX lo aprueba) | v(n+1) | `remision.modificada` | Como "modificar" | **Pendiente** |

