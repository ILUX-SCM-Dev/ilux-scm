// Recuperar una solicitud cuya cadena de acciones se detuvo (AUD-08): una acción se rechazó (por ejemplo, la
// versión cambió en otro dispositivo o un elemento se archivó) y las siguientes quedaron "bloqueada".
// Nada se descarta en silencio: lo último que escribió la persona vuelve al formulario, con la versión y el estado
// que tiene HOY el servidor, y después se quitan de la cola las acciones de esa cadena.
import { CAIDAS, entidadDe } from '../sinconexion/cola.js'
import { desdeApi, solicitudVacia, TIPOS_SOLICITUD } from './formulario.js'

const EDITABLES = ['EN_ELABORACION', 'DEVUELTA']

// Lo que escribió la persona, desde el cuerpo de la última acción que lo trae (crear o editar)
export function desdePayload(datos, id, catalogo = []) {
  const porId = new Map(catalogo.map((m) => [m.id, m]))
  const num = (v) => (v === null || v === undefined || v === '' ? null : Number(v))
  return {
    proyecto: datos.proyecto ?? null,
    fecha_requerida: datos.fecha_requerida ?? null,
    numero_servicio: num(datos.numero_servicio),
    numero_cotizacion_interna: /^\d+$/.test(datos.numero_cotizacion_interna || '')
      ? Number(datos.numero_cotizacion_interna)
      : null,
    ...Object.fromEntries(TIPOS_SOLICITUD.map(([k]) => [k, Boolean(datos[k])])),
    actividades: datos.actividades?.length ? [...datos.actividades] : [''],
    observaciones: datos.observaciones || '',
    elementos: (datos.elementos || []).map((e) => {
      const m = porId.get(e.material)
      return {
        material: e.material,
        codigo: m?.codigo || `#${e.material}`,
        nombre: m?.nombre || 'Elemento que ya no está en el catálogo',
        unidad: m?.unidad || '',
        admite_decimales: m?.admite_decimales ?? true,
        cantidad: Number(e.cantidad),
      }
    }),
    tecnicos: num(datos.tecnicos),
    auxiliares: num(datos.auxiliares),
    horas: num(datos.horas),
    dias: num(datos.dias),
    horario: datos.horario || '',
    vehiculo_empresa: datos.vehiculo_empresa ?? null,
    viaticos: datos.viaticos ?? null,
  }
}

// Acciones de la cadena de una entidad (de esta cuenta), en orden
export function cadena(acciones, entidad, usuarioId) {
  return acciones.filter((a) => a.usuarioId === usuarioId && entidadDe(a) === entidad)
}

export function idDeEntidad(entidad) {
  return entidad.startsWith('solicitud:') ? entidad.slice('solicitud:'.length) : null
}

/**
 * Arma el formulario a recuperar. Necesita señal: hay que saber si el servidor ya tiene la solicitud y en qué
 * versión y estado. Devuelve { form, aviso }. Lanza si la solicitud ya no se puede editar.
 */
export async function armarRecuperacion({ acciones, entidad, usuarioId, api, catalogo }) {
  const id = idDeEntidad(entidad)
  const lista = cadena(acciones, entidad, usuarioId)
  const conDatos = [...lista].reverse().find((a) => a.tipo === 'solicitud.crear' || a.tipo === 'solicitud.editar')
  let servidor = null
  try {
    servidor = await api.get(`/solicitudes/${id}/`)
  } catch (e) {
    if (e.status !== 404) throw e // sin señal u otro error: no se adivina
  }
  if (servidor && !EDITABLES.includes(servidor.estado)) {
    const e = new Error(
      `La solicitud ${servidor.numero || ''} ya está «${servidor.estado_nombre}» en el servidor: no se puede editar. Puedes descartar estas acciones.`,
    )
    e.codigo = 'no_editable'
    throw e
  }
  const base = servidor ? desdeApi(servidor, catalogo) : { ...solicitudVacia(), id }
  const local = conDatos ? desdePayload(conDatos.datos, id, catalogo) : {}
  const motivo = lista.find((a) => CAIDAS.includes(a.estado))?.error || ''
  return {
    form: { ...base, ...local, id, sinGuardar: true },
    aviso: `Recuperada${motivo ? ` (motivo: ${motivo})` : ''}. Revisa los datos y vuelve a guardar o enviar.`,
  }
}
