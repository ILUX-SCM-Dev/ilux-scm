// Acciones de la solicitud para la cola sin conexión (#31, D11). Cada una lleva su UUID como Idempotency-Key.
//
// La versión de la siguiente acción se puede predecir: el servidor sube exactamente 1 por cada edición o acción
// aceptada (AUD-07). Crear deja la versión en 1. Así, sin señal, se encolan "crear → editar → enviar" en orden y
// cada una lleva la versión correcta cuando llegue al servidor.
import { nuevaAccion } from '../sinconexion/cola.js'
import { aPayload } from './formulario.js'

const corto = (f) => f.numero || `Provisional ${f.id.slice(0, 6)}`
export const entidadSolicitud = (id) => `solicitud:${id}`

// Guardar el borrador: crearlo si el servidor no lo conoce, o editarlo con la versión que tenía la pantalla
export function accionGuardar(form, usuarioId) {
  const datos = aPayload(form)
  if (form.version == null) {
    return {
      accion: nuevaAccion({
        tipo: 'solicitud.crear',
        entidad: entidadSolicitud(form.id),
        ruta: '/solicitudes/',
        datos,
        resumen: `Solicitud ${corto(form)} · guardar borrador`,
        usuarioId,
      }),
      version: 1,
    }
  }
  const { id, ...resto } = datos
  return {
    accion: nuevaAccion({
      tipo: 'solicitud.editar',
      entidad: entidadSolicitud(form.id),
      ruta: `/solicitudes/${id}/`,
      metodo: 'PATCH',
      datos: { ...resto, version: form.version },
      resumen: `Solicitud ${corto(form)} · guardar cambios`,
      usuarioId,
    }),
    version: form.version + 1,
  }
}

export function accionEnviar(form, usuarioId) {
  return {
    accion: nuevaAccion({
      tipo: 'solicitud.enviar',
      entidad: entidadSolicitud(form.id),
      ruta: `/solicitudes/${form.id}/enviar/`,
      datos: { version: form.version },
      resumen: `Solicitud ${corto(form)} · enviar a revisión`,
      usuarioId,
    }),
    version: form.version + 1,
  }
}
