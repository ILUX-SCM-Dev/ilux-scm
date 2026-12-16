// Cola de acciones hechas sin señal (#25). Cada acción lleva su UUID, que viaja como Idempotency-Key: si la señal
// se corta en medio de la respuesta y se reenvía, el servidor no la repite.
//
// Reglas (docs/diseno/05-sin-conexion.md):
// 1. Se envía en orden y de a una. Si el fallo es pasajero (sin red, 5xx, 401, 408, 429, o 409 `en_proceso`: otra
//    copia de la misma acción se está guardando), se para y se reintenta después con esperas crecientes y el MISMO
//    UUID; las siguientes esperan su turno.
// 2. Si el servidor la rechaza por una regla (400, 403, 404, 409 `estado`/`version`, 422), queda "rechazada" con el
//    motivo y NO bloquea las demás. Un 409 se decide por su `codigo`, no por el número (AUD-01).
// 3. Solo se envían las acciones del usuario con sesión.
import { uuid } from '../util.js'

export const ESPERAS_SEG = [5, 15, 30, 60, 120, 300]

export function nuevaAccion({ tipo, ruta, metodo = 'POST', datos, resumen, usuarioId, creada }) {
  return {
    id: uuid(),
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
 * Devuelve { enviadas, rechazadas, detenida }.
 */
export async function procesar(acciones, { usuarioId, enviar, guardar, quitar, ahora = Date.now() }) {
  let enviadas = 0
  let rechazadas = 0
  for (const a of acciones) {
    if (a.estado !== 'pendiente' || a.usuarioId !== usuarioId) continue
    if (a.proximoIntento > ahora) return { enviadas, rechazadas, detenida: true }
    try {
      await enviar(a)
      await quitar(a.id)
      enviadas += 1
    } catch (e) {
      if (!esTemporal(e)) {
        await guardar({ ...a, estado: 'rechazada', error: e.message, codigo: e.codigo || '' })
        rechazadas += 1
        continue
      }
      const espera = ESPERAS_SEG[Math.min(a.intentos, ESPERAS_SEG.length - 1)] * 1000
      await guardar({ ...a, intentos: a.intentos + 1, proximoIntento: ahora + espera, error: e.message })
      return { enviadas, rechazadas, detenida: true }
    }
  }
  return { enviadas, rechazadas, detenida: false }
}

// ¿La sesión todavía vale? Sin señal no se puede preguntar al servidor: se usa la hora que dio al iniciar (#25)
export function sesionVigente(user, ahora = Date.now()) {
  if (!user?.sesion_vence) return true // usuario guardado por una versión anterior: decide el servidor al volver
  return new Date(user.sesion_vence).getTime() > ahora
}
