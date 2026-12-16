# 02 · Estados

Los cambios de estado viven **solo** en la capa de servicios (`solicitudes/servicios.py`, `remisiones/servicios.py`, `recepcion/servicios.py`, D23). Cada transición: revisa el perfil, revisa el estado actual y la `version`, guarda, escribe en la bitácora y publica su aviso después del commit (D22). Ninguna vista ni serializer cambia `estado` directamente.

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
    PendienteAprobacionCliente --> PendienteAutorizacion: marcar aprobación del cliente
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
| marcar aprobación del cliente | Líder | Pendiente de aprobación del cliente | — |
| firmar | Líder o Director | Pendiente de autorización (o En revisión con "aprobar y firmar"); con una firma basta (D2) | `solicitud.autorizada` → ALMACEN y solicitante |
| primera remisión | Sistema (al crear almacén la remisión en preparación) | Autorizada | `solicitud.en_despacho` → solicitante |
| remisionada completamente | Sistema (al generar la remisión marcada como última) | En proceso de despacho | `solicitud.remisionada` → solicitante, LIDER |
| cancelar | Solicitante antes de cualquier autorización; Líder o Admin hasta Autorizada sin remisiones generadas (Q3) | Motivo obligatorio; el número no se reutiliza (D7) | `solicitud.cancelada` → solicitante, LIDER, y ALMACEN si estaba autorizada |

Reglas fijas:
- Un borrador puede quedarse así indefinidamente (D8) y puede estar incompleto.
- Desde que se envía, toda transición vuelve a exigir proyecto, fecha requerida y al menos un elemento (`requisitos()` en `solicitudes/servicios.py`, AUD-05). La líder no puede dejarla sin elementos en la revisión: para anularla, la cancela. La validación va antes de guardar la firma, así un rechazo no deja firma, aviso ni cambios.
- Si a quien hizo la solicitud le cambian el perfil y deja de ser operativo, ya no la edita, envía ni cancela; la líder o el administrador sí pueden cancelarla.
- La solicitud original no cambia cuando almacén prepara el despacho (§7.2): almacén trabaja sobre la remisión.
- "Las firmas solo aparecen en la vista de la líder y del director" (D1): la API no las devuelve a otros perfiles.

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
| crear en preparación | Almacén | Solicitud Autorizada o En proceso de despacho; manual en cualquier día, siempre ligada a una solicitud (D14, P3) | `remision.en_preparacion` → ALMACEN (para que dos personas de almacén no preparen la misma) |
| editar preparación | Almacén | En preparación; sin justificar (D5) | — |
| generar | Almacén | Con señal; al menos un elemento; marca si es la última (D5); número de 4 dígitos (D9) | `remision.generada` → solicitante |
| despachar | Almacén | Generada; conductor obligatorio, solo el nombre (D15, P5) | `remision.despachada` → solicitante y OPERATIVO (cualquiera puede recibirla, P2) |
| recibir | Operativo/Ingeniería que escanea (D16, Q5) | Despachada o Pendiente de entrega; la primera firma gana (P2); también sin señal | `remision.recibida` → ALMACEN, LIDER, solicitante |
| pendiente de entrega | Almacén o Líder | Despachada; motivo obligatorio (D29) | `remision.pendiente_entrega` → ALMACEN, LIDER, solicitante |
| modificar (versión nueva) | Almacén | Generada en adelante, sin Anulada; motivo obligatorio; la versión anterior, su PDF y la recepción quedan intactos (D7) | `remision.modificada` → receptor (si ya se recibió) y solicitante |
| anular | Almacén o Líder | Generada, Despachada o Pendiente de entrega; motivo obligatorio; el número no se reutiliza | `remision.anulada` → solicitante, ALMACEN |

Recepción ≠ estado propio: es la tabla `Recepcion` (ver [01](01-modelo-de-datos.md)). El estado de la remisión pasa a Recibida o Recibida con novedades en la misma transacción en que se guarda la recepción.
