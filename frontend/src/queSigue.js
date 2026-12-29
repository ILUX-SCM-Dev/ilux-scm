// AUD-114: qué falta para que una solicitud o una remisión avance, y quién lo hace. Todas las frases viven aquí.
// No es una regla: quién puede hacer qué lo decide el servidor (`acciones`). Esto solo lo cuenta en palabras, también
// sin señal. `toca` dice si le toca a quien está mirando.

const FIRMA = 'Falta la firma de la líder o de la directora.'

/** s: detalle de la solicitud · mira: { id, almacen } (quién la está viendo) */
export function sigueSolicitud(s, mira = {}) {
  const puede = (a) => (s.acciones || []).includes(a)
  const propia = s.solicitante === mira.id
  const quien = s.solicitante_nombre || 'quien la pidió'
  const firmada = (s.autorizaciones || []).length > 0
  const toca = (texto) => ({ toca: true, texto })
  const espera = (texto) => ({ toca: false, texto })
  switch (s.estado) {
    case 'EN_ELABORACION':
      return propia
        ? toca('Todavía no la has enviado y nadie más la ve. Toca «Continuar», revísala y envíala a revisión.')
        : espera(`Falta que ${quien} la termine y la envíe a revisión.`)
    case 'EN_REVISION':
      if (puede('aprobar_revision'))
        return toca('Revísala y luego apruébala o devuélvela para corrección. Almacén todavía no la ve.')
      return espera(
        propia
          ? 'La líder de servicios la está revisando. Te avisamos cuando la apruebe o si hay que corregir algo.'
          : 'Falta que la líder de servicios la revise. Almacén todavía no la ve.',
      )
    case 'DEVUELTA':
      return propia
        ? toca('Hay que corregirla. Lee abajo qué te pidieron, toca «Corregir y reenviar» y envíala otra vez.')
        : espera(`Falta que ${quien} la corrija y la envíe otra vez.`)
    case 'PENDIENTE_APROBACION_CLIENTE': {
      const despues = firmada
        ? 'Ya tiene la firma: después de eso pasa a almacén.'
        : 'Después falta la firma de la líder o de la directora. Almacén todavía no la ve.'
      return puede('aprobacion_cliente')
        ? toca(`Falta que el cliente apruebe la cotización. Cuando la apruebe, márcalo aquí. ${despues}`)
        : espera(`Falta que el cliente apruebe la cotización y que la líder de servicios lo marque aquí. ${despues}`)
    }
    case 'PENDIENTE_AUTORIZACION':
      return puede('firmar')
        ? toca(`${FIRMA} Puedes firmarla tú. Almacén la verá cuando esté firmada.`)
        : espera(`${FIRMA} Almacén la verá cuando esté firmada.`)
    case 'AUTORIZADA':
      return mira.almacen
        ? toca('Ya está firmada. Toca «Preparar despacho» para armar lo que se va a enviar.')
        : espera('Ya está firmada y almacén ya la ve. Falta que almacén prepare el despacho.')
    case 'EN_PROCESO_DESPACHO':
      return mira.almacen
        ? toca('Termina de enviar lo que falta. Si ya no se va a enviar nada más, cierra el despacho.')
        : espera('Almacén está preparando o enviando lo que se pidió. Cada remisión dice si ya se puede recibir.')
    case 'REMISIONADA':
      return espera('Almacén no va a enviar nada más. Mira en cada remisión si ya la recibieron.')
    case 'CANCELADA':
      return espera('Se canceló: no se envía nada. Si todavía se necesita, hay que hacer una solicitud nueva.')
    default:
      return null
  }
}

/** d: detalle de la remisión · mira: { almacen, recibe } */
export function sigueRemision(d, mira = {}) {
  const puede = (a) => (d.acciones || []).includes(a)
  const toca = (texto) => ({ toca: true, texto })
  const espera = (texto) => ({ toca: false, texto })
  switch (d.estado) {
    case 'EN_PREPARACION':
      return puede('editar')
        ? toca('Revisa lo que se va a enviar y toca «Generar remisión» para darle número.')
        : espera('Almacén la está preparando. Todavía no se puede recibir.')
    case 'GENERADA':
      return puede('despachar')
        ? toca('Falta despacharla: escribe quién la lleva y toca «Despachar». Antes de eso no la pueden recibir.')
        : espera('Falta que almacén la despache. Todavía no se puede recibir.')
    case 'DESPACHADA':
      return mira.recibe
        ? toca('Va en camino y ya se puede recibir. Escanea el código QR de la hoja que trae el conductor.')
        : espera('Va en camino. Falta que quien la reciba en la obra escanee el código QR de la hoja y firme.')
    case 'PENDIENTE_ENTREGA':
      if (puede('despachar'))
        return toca('No llegó a la obra. Vuelve a despacharla, modifícala o anúlala. Si aparece, se puede recibir.')
      return espera('No llegó a la obra. Falta que almacén la vuelva a despachar. Si aparece, se puede recibir.')
    case 'RECIBIDA':
      return espera('Ya la recibieron y la firmaron. No falta nada.')
    case 'RECIBIDA_NOVEDADES':
      return espera('Ya la recibieron y la firmaron, pero algo llegó distinto. Mira abajo las novedades.')
    case 'ANULADA':
      return espera('Se anuló: no se recibe y lo que llevaba no cuenta como enviado.')
    default:
      return null
  }
}

/** En la lista de remisiones de una solicitud: ¿ya se puede recibir? */
export const seRecibe = (estado) =>
  ({
    EN_PREPARACION: 'Todavía no se puede recibir: almacén la está preparando.',
    GENERADA: 'Todavía no se puede recibir: falta que almacén la despache.',
    DESPACHADA: 'Ya se puede recibir.',
    PENDIENTE_ENTREGA: 'No llegó a la obra. Si aparece, se puede recibir.',
    RECIBIDA: 'Ya la recibieron.',
    RECIBIDA_NOVEDADES: 'Ya la recibieron, con novedades.',
    ANULADA: 'Se anuló: no se recibe.',
  })[estado] || ''

/** Lo que hace cada botón de la tarjeta de revisión y autorización */
export function explicaBotones(s) {
  const puede = (a) => (s.acciones || []).includes(a)
  if (s.estado === 'EN_REVISION' && puede('devolver'))
    return 'Mira abajo los datos y los elementos. «Aprobar» la deja seguir. «Devolver» se la regresa a quien la pidió, con lo que hay que corregir. «Modificar» es para cambiarla tú.'
  if (puede('aprobacion_cliente'))
    return 'Cuando el cliente diga que sí a la cotización, márcalo aquí. No hay que adjuntar nada.'
  if (puede('firmar'))
    return 'Al firmar, la solicitud pasa a almacén y se le avisa. Basta con una firma: la de la líder o la de la directora.'
  if (puede('cancelar')) return 'Si ya no se necesita, cancélala. Te pide el motivo y no se puede deshacer.'
  return ''
}

/** Qué pasa con cada opción del diálogo de aprobar */
export function opcionesAprobar(s) {
  // El servidor dice si espera al cliente (depende de la configuración). Una copia vieja no trae el dato
  if (s.espera_aprobacion_cliente ?? s.tipo_cotizacion)
    return {
      firmar: 'queda firmada, pero falta la aprobación del cliente. Cuando la marques, pasa a almacén.',
      sinFirmar: 'faltan la aprobación del cliente y la firma. Almacén todavía no la ve.',
    }
  return {
    firmar: 'pasa a almacén de una vez.',
    sinFirmar: 'queda esperando la firma de la líder o de la directora. Almacén todavía no la ve.',
  }
}

/** Confirmación después de una acción: en qué quedó y qué falta */
export function quedo(que, estadoNombre, sigue) {
  return `${que} quedó en «${estadoNombre}».${sigue ? ` ${sigue.texto}` : ''}`
}
