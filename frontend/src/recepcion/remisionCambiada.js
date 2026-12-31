// AUD-119: almacén puede cambiar la remisión mientras alguien la está recibiendo (versión nueva, D7). Lo que la persona
// ya marcó y escribió pasa a la versión nueva. Se compara por material: en cada versión el elemento tiene otro id.
import { cantidadConUnidad, nombrador } from '../nombres.js'

export const VACIA = { resultado: '', recibido: '', novedad: '' }

// "llegó 1 · Uno llegó roto"
const loEscrito = (f = VACIA) =>
  [f.recibido.trim() && `llegó ${f.recibido.trim()}`, f.novedad.trim()].filter(Boolean).join(' · ')

export const vacias = (rem) => Object.fromEntries(rem.elementos.map((e) => [e.material, VACIA]))
export const hayAlgo = (filas) => Object.values(filas).some((f) => f.resultado || f.recibido || f.novedad)

// AUD-129: lo que quedó guardado en el celular ({ rem, filas, cambio }), puesto en la remisión que se acaba de abrir.
// Si almacén la cambió mientras tanto, pasa a la versión nueva con el mismo aviso de siempre
export function retomar(guardada, rem) {
  if (!guardada) return { filas: vacias(rem), cambio: null, retomada: false }
  if (guardada.rem.version === rem.version)
    return { filas: { ...vacias(rem), ...guardada.filas }, cambio: guardada.cambio, retomada: true }
  const { filas, ...cambio } = pasarALaNueva(guardada.rem, rem, guardada.filas)
  return { filas, cambio: { ...cambio, habiaFirma: false }, retomada: true }
}

// Devuelve las respuestas para la versión nueva, qué decir en cada elemento que cambió y los que ya no vienen
export function pasarALaNueva(antes, ahora, filas) {
  const previos = new Map(antes.elementos.map((e) => [e.material, e]))
  const nuevas = {}
  const cambios = {}
  for (const e of ahora.elementos) {
    const previo = previos.get(e.material)
    const f = filas[e.material] || VACIA
    previos.delete(e.material)
    nuevas[e.material] = f
    if (!previo) cambios[e.material] = 'Almacén agregó este elemento.'
    else if (Number(previo.cantidad) !== Number(e.cantidad) || previo.unidad !== e.unidad) {
      cambios[e.material] =
        `Almacén cambió la cantidad. Antes decía ${cantidadConUnidad(previo.cantidad, previo.unidad)}.`
      // «Recibido» quiere decir que llegó completo: con otra cantidad hay que volver a contestar
      if (f.resultado === 'RECIBIDO') nuevas[e.material] = { ...f, resultado: '' }
    }
  }
  const nombre = nombrador(antes.elementos)
  const quitados = [...previos.values()].map((e) => ({
    material: e.material,
    nombre: nombre(e),
    escrito: loEscrito(filas[e.material]),
  }))
  return { filas: nuevas, cambios, quitados }
}
