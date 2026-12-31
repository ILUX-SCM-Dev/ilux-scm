// Cola de acciones hechas sin señal (#25). Cada acción lleva su UUID, que viaja como Idempotency-Key: si la señal
// se corta en medio de la respuesta y se reenvía, el servidor no la repite.
//
// Reglas (docs/diseno/05-sin-conexion.md):
// 1. Se envía en orden y de a una. Si el fallo es pasajero (sin red, 5xx, 401, 408, 429, o 409 `en_proceso`: otra
//    copia de la misma acción se está guardando), se para y se reintenta después con esperas crecientes y el MISMO
//    UUID; las siguientes esperan su turno. Excepción (AUD-135): si el MISMO envío recibe 3 respuestas 500 seguidas,
//    el problema es de ese envío y no del servidor: se sigue intentando, pero ya solo hace esperar a los de su entidad.
// 2. Si el servidor la rechaza por una regla (400, 403, 404, 409 `estado`/`version`, 422), queda "rechazada" con el
//    motivo y NO bloquea las demás. Un 409 se decide por su `codigo`, no por el número (AUD-01).
// 3. Solo se envían las acciones del usuario con sesión.
// 4. Cada acción pertenece a una entidad (una solicitud, una remisión). Si una acción de una entidad se rechaza, las
//    siguientes de ESA entidad no se envían: quedan "bloqueada" con la causa original, porque dependen de ella (la
//    versión que llevan ya no sería la del servidor). Las de otras entidades siguen (AUD-08, auditoría 2).
import { uuid } from '../util.js'

export const ESPERAS_SEG = [5, 15, 30, 60, 120, 300]
const FALLOS_500 = 3
// ¿El servidor falla siempre con este envío? (AUD-135)
export const estaAtascada = (a) => a.estado === 'pendiente' && (a.fallos500 || 0) >= FALLOS_500

export function nuevaAccion({ tipo, ruta, metodo = 'POST', datos, resumen, usuarioId, creada, entidad }) {
  return {
    id: uuid(),
    entidad: entidad || '',
    tipo,
    ruta,
    metodo,
    datos,
    resumen: resumen || tipo,
    usuarioId,
    creada: creada || new Date().toISOString(),
    estado: 'pendiente',
    error: '',
    intentos: 0,
    proximoIntento: 0,
  }
}

// Entidad de una acción. Las guardadas antes de AUD-08 no la traen: se deduce del tipo y la ruta (compatibilidad
// con lo que ya hay en IndexedDB). Sin entidad conocida, la acción es independiente.
export function entidadDe(a) {
  if (a.entidad) return a.entidad
  if (a.tipo?.startsWith('solicitud.')) {
    const id = a.datos?.id || a.ruta?.match(/\/solicitudes\/([^/]+)\//)?.[1]
    if (id) return `solicitud:${id}`
  }
  if (a.tipo?.startsWith('remision.') && a.datos?.id) return `remision:${a.datos.id}`
  return `accion:${a.id}`
}

// Estados que cortan la cadena de una entidad
export const CAIDAS = ['rechazada', 'bloqueada']

// Remisión del prototipo firmada sin señal
export function accionRemision(payload, usuarioId, creada) {
  const n = payload.items?.length || 0
  return nuevaAccion({
    tipo: 'remision.guardar',
    ruta: '/remisiones/guardar/',
    datos: payload,
    resumen: `Remisión firmada · ${n} ítem${n === 1 ? '' : 's'}`,
    usuarioId,
    creada,
  })
}

// Fallos que se arreglan solos esperando. Todo lo demás es un rechazo definitivo de esa acción.
const CODIGOS_TEMPORALES = ['en_proceso', 'cambiar_clave'] // cambiar_clave: se envía después de crear su clave
export function esTemporal(e) {
  const s = e?.status
  if (!s) return true // sin red o error que no es de la API
  if (s >= 500 || [401, 408, 429].includes(s)) return true
  return CODIGOS_TEMPORALES.includes(e.codigo)
}

/**
 * Envía lo pendiente. `enviar(accion)` hace la petición (lanza ApiError); `guardar` y `quitar` tocan IndexedDB.
 * Devuelve { enviadas, rechazadas, bloqueadas, detenida }.
 */
export async function procesar(acciones, { usuarioId, enviar, guardar, quitar, ahora = Date.now() }) {
  let enviadas = 0
  let rechazadas = 0
  let bloqueadas = 0
  // Entidad -> acción que la cortó (rechazada antes, en esta vuelta o en una anterior)
  const cortadas = new Map()
  const esperando = new Set() // entidades con un envío atascado: los suyos esperan y los demás siguen (AUD-135)
  const fin = (detenida) => ({ enviadas, rechazadas, bloqueadas, detenida })
  for (const a of acciones) {
    if (a.usuarioId !== usuarioId) continue
    const entidad = entidadDe(a)
    if (CAIDAS.includes(a.estado)) {
      if (!cortadas.has(entidad)) cortadas.set(entidad, a)
      continue
    }
    if (a.estado !== 'pendiente') continue
    const causa = cortadas.get(entidad)
    if (causa) {
      const motivo = causa.estado === 'bloqueada' ? causa.error : `antes se rechazó «${causa.resumen}»: ${causa.error}`
      await guardar({ ...a, estado: 'bloqueada', bloqueadaPor: causa.bloqueadaPor || causa.id, error: motivo })
      bloqueadas += 1
      continue
    }
    if (esperando.has(entidad)) continue
    if (a.proximoIntento > ahora) {
      if (!estaAtascada(a)) return fin(true)
      esperando.add(entidad)
      continue
    }
    try {
      await enviar(a)
      await quitar(a.id)
      enviadas += 1
    } catch (e) {
      if (!esTemporal(e)) {
        const rechazada = { ...a, estado: 'rechazada', error: e.message, codigo: e.codigo || '' }
        await guardar(rechazada)
        cortadas.set(entidad, rechazada)
        rechazadas += 1
        continue
      }
      const espera = ESPERAS_SEG[Math.min(a.intentos, ESPERAS_SEG.length - 1)] * 1000
      const fallos500 = e.status === 500 ? (a.fallos500 || 0) + 1 : 0
      const sigue = { ...a, intentos: a.intentos + 1, proximoIntento: ahora + espera, error: e.message, fallos500 }
      await guardar(sigue)
      if (!estaAtascada(sigue)) return fin(true)
      esperando.add(entidad)
    }
  }
  return fin(false)
}

// ¿La sesión todavía vale? Sin señal no se puede preguntar al servidor: se usa la hora que dio al iniciar (#25)
export function sesionVigente(user, ahora = Date.now()) {
  if (!user?.sesion_vence) return true // usuario guardado por una versión anterior: decide el servidor al volver
  return new Date(user.sesion_vence).getTime() > ahora
}
