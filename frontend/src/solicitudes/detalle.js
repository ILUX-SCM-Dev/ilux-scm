// Detalle de una solicitud: se pide a la API y se guarda una copia en el celular (IndexedDB, por usuario) para
// verla y corregir una devuelta sin señal (#32, D11). La copia se borra al cerrar sesión con el resto (D25).
//
// AUD-19: toda escritura lleva la marca de la sesión local tomada ANTES de pedir los datos (si se cerró sesión
// mientras tanto, no se escribe) y no reemplaza una copia con versión mayor (una respuesta vieja que llega tarde).
// AUD-21: la copia solo se usa si no hubo respuesta del servidor (sin red, tiempo agotado o caído); un 403 o un 404
// se respetan.
import { api, usarCopiaLocal } from '../api.js'
import { guardarSiVigente, leerDato, marcaSesion } from '../sinconexion/almacen.js'

const clave = (usuarioId, id) => `solicitud_${usuarioId}_${id}`

// { datos, deCopia }: del servidor si responde; si no, la última copia guardada. Lanza si no hay ninguna.
export async function obtenerDetalle(usuarioId, id) {
  const marca = await marcaSesion()
  try {
    const datos = await api.get(`/solicitudes/${id}/`)
    await guardarSiVigente(clave(usuarioId, id), datos, { marca, siMasNueva: true }).catch(() => {})
    return { datos, deCopia: false }
  } catch (e) {
    if (!usarCopiaLocal(e)) throw e // 404, 403…: la API manda
    const copia = await leerDato(clave(usuarioId, id)).catch(() => null)
    if (!copia) throw e
    return { datos: copia, deCopia: true }
  }
}

// Descarga en segundo plano el detalle de las que se pueden corregir, para tenerlas sin señal. Nunca lanza.
// Se salta las que ya tienen copia con esa misma versión (la lista trae la versión): no se descarga de más.
//
// AUD-33: `marca` es la de la sesión en que se pidió la lista. Si se omite se toma ahora, pero quien descargó la lista
// debe pasar la suya: si se cerró sesión entre la lista y esta descarga, no se adopta la marca de la sesión nueva.
export async function guardarParaSinSenal(usuarioId, resumenes, marca) {
  if (marca === undefined) marca = await marcaSesion()
  for (const r of resumenes) {
    if ((await marcaSesion()) !== marca) return // se cerró sesión: no se sigue descargando
    try {
      const previa = await leerDato(clave(usuarioId, r.id))
      if (previa && r.version != null && previa.version >= r.version) continue
      const datos = await api.get(`/solicitudes/${r.id}/`)
      if (!(await guardarSiVigente(clave(usuarioId, r.id), datos, { marca, siMasNueva: true }))) {
        if ((await marcaSesion()) !== marca) return // se cerró sesión: no se sigue descargando
      }
    } catch {
      /* sin señal o error: se intenta la próxima vez */
    }
  }
}

// Copia nueva después de una acción de revisión (#34, #35): así la copia sin señal no queda atrás
export async function guardarDetalle(usuarioId, datos, marca) {
  await guardarSiVigente(clave(usuarioId, datos.id), datos, { marca, siMasNueva: true })
}
