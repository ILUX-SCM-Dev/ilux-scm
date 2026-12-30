import { fmtDia } from '../util.js'

// AUD-142: dos administradores a la vez. Lo que esta persona escribió se queda; lo que no tocó se pone al día; y se dice
// qué cambió la otra persona. Los nombres llevan el formato al que pertenecen: hay tres «Código» en la pantalla.
const NOMBRES = {
  nombre: 'Nombre de la empresa',
  nit: 'NIT',
  direccion: 'Dirección',
  telefono: 'Teléfono',
  correo: 'Correo',
  color_principal: 'Color principal',
  formato_remision_codigo: 'Código del formato de la remisión',
  formato_remision_version: 'Versión del formato de la remisión',
  formato_remision_vigencia: 'Vigencia del formato de la remisión',
  formato_solicitud_codigo: 'Código del formato de la solicitud',
  formato_solicitud_version: 'Versión del formato de la solicitud',
  formato_solicitud_vigencia: 'Vigencia del formato de la solicitud',
  formato_recepcion_codigo: 'Código del formato del soporte de recepción',
  formato_recepcion_version: 'Versión del formato del soporte de recepción',
  formato_recepcion_vigencia: 'Vigencia del formato del soporte de recepción',
  prefijo_solicitud: 'Prefijo de las solicitudes',
  digitos_remision: 'Dígitos del número de remisión',
  sesion_horas: 'Horas que dura una sesión',
  solicitud_reinicia_anual: '¿El número de solicitud vuelve a 0001 cada año?',
  aprobacion_cliente_con_cotizacion: '¿Con la casilla Cotización se pide la aprobación del cliente?',
  remision_manual: '¿Almacén puede hacer remisiones manuales otro día?',
}

const igual = (a, b) => (a ?? '') === (b ?? '')

function texto(campo, v) {
  if (typeof v === 'boolean') return v ? '«Sí»' : '«No»'
  if (v === null || v === undefined || v === '') return 'vacío'
  return `«${campo.endsWith('_vigencia') ? fmtDia(v) : v}»`
}

// Solo lo que esta persona cambió: así guardar no pisa lo demás
export const loCambiado = (base, mio) =>
  Object.fromEntries(Object.keys(NOMBRES).flatMap((k) => (igual(base[k], mio[k]) ? [] : [[k, mio[k]]])))

export function juntar(base, mio, ultimo) {
  const cambios = Object.keys(NOMBRES)
    .filter((k) => !igual(base[k], ultimo[k]))
    .map((k) => {
      const choca = !igual(base[k], mio[k]) && !igual(mio[k], ultimo[k])
      return choca
        ? `${NOMBRES[k]}: la otra persona puso ${texto(k, ultimo[k])} y tú pusiste ${texto(k, mio[k])}.`
        : `${NOMBRES[k]}: ahora dice ${texto(k, ultimo[k])}.`
    })
  return { datos: { ...ultimo, ...loCambiado(base, mio) }, cambios }
}
