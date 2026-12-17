// Detalle de una solicitud: se pide a la API y se guarda una copia en el celular (IndexedDB, por usuario) para
// verla y corregir una devuelta sin señal (#32, D11). La copia se borra al cerrar sesión con el resto (D25).
import { api } from '../api.js'
import { guardarDato, leerDato } from '../sinconexion/almacen.js'

const clave = (usuarioId, id) => `solicitud_${usuarioId}_${id}`

// { datos, deCopia }: del servidor si hay señal; si no, la última copia guardada. Lanza si no hay ninguna.
export async function obtenerDetalle(usuarioId, id) {
  try {
    const datos = await api.get(`/solicitudes/${id}/`)
    await guardarDato(clave(usuarioId, id), datos).catch(() => {})
    return { datos, deCopia: false }
  } catch (e) {
    if (!e.sinConexion) throw e // 404, 403…: la API manda
    const copia = await leerDato(clave(usuarioId, id)).catch(() => null)
    if (!copia) throw e
    return { datos: copia, deCopia: true }
  }
}

// Descarga en segundo plano el detalle de las que se pueden corregir, para tenerlas sin señal. Nunca lanza
export async function guardarParaSinSenal(usuarioId, ids) {
  for (const id of ids) {
    try {
      await guardarDato(clave(usuarioId, id), await api.get(`/solicitudes/${id}/`))
    } catch {
      /* sin señal o error: se intenta la próxima vez */
    }
  }
}

// Copia nueva después de una acción de revisión (#34, #35): así la copia sin señal no queda atrás
export async function guardarDetalle(usuarioId, datos) {
  await guardarDato(clave(usuarioId, datos.id), datos)
}
