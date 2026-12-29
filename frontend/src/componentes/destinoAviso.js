// #55: a dónde lleva un aviso guardado. La usan la campana y la bandeja. Los avisos de solicitudes y los de remisiones
// guardados apuntan a la solicitud (#41–#44, #48); la API decide si esa persona la puede ver.
const VE_SOLICITUDES = ['solicitud.crear', 'solicitud.ver_todas', 'solicitud.ver_autorizadas']

export function destinoAviso(aviso, puede) {
  // AUD-109: este apunta a la remisión, porque lo que falta es marcarla como despachada
  if (aviso.tipo === 'remision.sin_despachar')
    return puede('remision.preparar') ? `/despachos/${aviso.objeto_id}` : null
  const deSolicitud = aviso.tipo.startsWith('solicitud.') || aviso.tipo.startsWith('remision.')
  return deSolicitud && VE_SOLICITUDES.some(puede) ? `/solicitudes/${aviso.objeto_id}` : null
}
