// Copia local de "Mis solicitudes" (AUD-17). Una sola colección por usuario con todo lo descargado: la primera
// página, las siguientes ("Ver más") y lo que trajo una búsqueda. Se actualiza por id (sin duplicados), la versión
// más nueva gana, se ordena como la lista del servidor (más recientes primero) y se guarda hasta un tope razonable.
// Se borra al cerrar sesión con el resto de la copia (D25) y no se escribe si se cerró sesión mientras se
// descargaba (AUD-19).
import { actualizarSiVigente, leerDato } from '../sinconexion/almacen.js'

export const TOPE_LISTA = 300 // ~150 KB; el operativo rara vez tiene más solicitudes abiertas que esto
const clave = (usuarioId) => `mis_solicitudes_${usuarioId}`

export async function leerLista(usuarioId) {
  return (await leerDato(clave(usuarioId)).catch(() => null)) || []
}

export function unir(previa, nuevas) {
  const porId = new Map(previa.map((s) => [s.id, s]))
  for (const s of nuevas) {
    const ya = porId.get(s.id)
    if (!ya || (s.version ?? 0) >= (ya.version ?? 0)) porId.set(s.id, s)
  }
  return [...porId.values()].sort((a, b) => String(b.creada_en).localeCompare(String(a.creada_en))).slice(0, TOPE_LISTA)
}

// Suma lo descargado a la copia. Devuelve la colección resultante (o null si no se escribió). Lee, une y escribe
// en una sola transacción (AUD-34): "Ver más" y una búsqueda que terminan a la vez no se pierden filas.
export async function guardarEnLista(usuarioId, nuevas, marca) {
  return actualizarSiVigente(clave(usuarioId), (previa) => unir(previa || [], nuevas), { marca })
}
