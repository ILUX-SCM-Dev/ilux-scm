import 'fake-indexeddb/auto'
import { describe, expect, it, vi } from 'vitest'
import {
  borrarTodo,
  colaGuardar,
  colaListar,
  colaQuitar,
  guardarDato,
  leerDato,
  migrarDesdeLocalStorage,
} from './almacen.js'
import { accionRemision, entidadDe, estaAtascada, esTemporal, ESPERAS_SEG, procesar, sesionVigente } from './cola.js'

class ApiError extends Error {
  constructor(status, msg = 'x', codigo = '') {
    super(msg)
    this.status = status
    this.codigo = codigo
  }
}

function memoria(acciones) {
  const m = new Map(acciones.map((a) => [a.id, a]))
  return {
    m,
    guardar: async (a) => m.set(a.id, a),
    quitar: async (id) => m.delete(id),
  }
}

const rem = (n, u = 7) => accionRemision({ id: `r${n}`, items: [{}, {}] }, u, `2027-01-0${n}T10:00:00Z`)

describe('procesar la cola', () => {
  // AUD-01: solo los fallos pasajeros se reintentan; los rechazos de una regla quedan "rechazada"
  it.each([
    ['409 en_proceso (otra copia guardándose)', new ApiError(409, 'x', 'en_proceso'), true],
    ['409 de una regla (estado, version)', new ApiError(409, 'x', 'estado'), false],
    ['422 clave reutilizada', new ApiError(422, 'x', 'clave_reutilizada'), false],
    ['400 validación', new ApiError(400, 'x', 'validacion'), false],
    ['403 sin permiso', new ApiError(403, 'x', 'permission_denied'), false],
    ['403 debe cambiar la clave temporal', new ApiError(403, 'x', 'cambiar_clave'), true],
    ['401 sesión vencida', new ApiError(401), true],
    ['408', new ApiError(408), true],
    ['429', new ApiError(429), true],
    ['500', new ApiError(500), true],
    ['503', new ApiError(503), true],
    ['sin red (status 0)', new ApiError(0), true],
    ['fetch que falla', new TypeError('Failed to fetch'), true],
  ])('%s → temporal=%s', (_, e, temporal) => {
    expect(esTemporal(e)).toBe(temporal)
  })

  it('un 409 en_proceso queda pendiente con el mismo UUID, para, y luego se envía en orden', async () => {
    const a = [rem(1), rem(2)]
    const mem = memoria(a)
    const ids = []
    let primero = true
    const enviar = vi.fn(async (x) => {
      ids.push(x.id)
      if (primero) {
        primero = false
        throw new ApiError(409, 'Esta acción ya se está procesando.', 'en_proceso')
      }
    })
    const r1 = await procesar(a, { usuarioId: 7, enviar, ...mem, ahora: 1000 })
    expect(r1).toEqual({ enviadas: 0, rechazadas: 0, bloqueadas: 0, detenida: true })
    const guardada = mem.m.get(a[0].id)
    expect(guardada).toMatchObject({ estado: 'pendiente', intentos: 1, proximoIntento: 1000 + ESPERAS_SEG[0] * 1000 })
    expect(mem.m.get(a[1].id).intentos).toBe(0) // la siguiente no se intentó: espera su turno
    const r2 = await procesar([...mem.m.values()], { usuarioId: 7, enviar, ...mem, ahora: 1000 + 60000 })
    expect(r2).toEqual({ enviadas: 2, rechazadas: 0, bloqueadas: 0, detenida: false })
    expect(ids).toEqual([a[0].id, a[0].id, a[1].id]) // mismo UUID en el reintento, y en orden
  })

  it('la espera crece con cada intento y no pasa del máximo', async () => {
    let accion = rem(1)
    const mem = memoria([accion])
    const esperas = []
    for (let i = 0; i < ESPERAS_SEG.length + 2; i++) {
      const ahora = accion.proximoIntento
      const enviar = async () => Promise.reject(new ApiError(503))
      await procesar([accion], { usuarioId: 7, enviar, ...mem, ahora })
      accion = mem.m.get(accion.id)
      esperas.push((accion.proximoIntento - ahora) / 1000)
    }
    expect(esperas).toEqual([...ESPERAS_SEG, ESPERAS_SEG.at(-1), ESPERAS_SEG.at(-1)])
  })

  it('envía en orden y quita lo enviado', async () => {
    const a = [rem(1), rem(2)]
    const mem = memoria(a)
    const orden = []
    const r = await procesar(a, { usuarioId: 7, enviar: async (x) => orden.push(x.datos.id), ...mem })
    expect(r).toEqual({ enviadas: 2, rechazadas: 0, bloqueadas: 0, detenida: false })
    expect(orden).toEqual(['r1', 'r2'])
    expect(mem.m.size).toBe(0)
  })

  it('un rechazo del servidor no bloquea las siguientes', async () => {
    const a = [rem(1), rem(2)]
    const mem = memoria(a)
    const enviar = vi.fn(async (x) => {
      if (x.datos.id === 'r1') throw new ApiError(409, 'Ya la recibió otra persona')
    })
    const r = await procesar(a, { usuarioId: 7, enviar, ...mem })
    expect(r).toEqual({ enviadas: 1, rechazadas: 1, bloqueadas: 0, detenida: false })
    expect(mem.m.get(a[0].id)).toMatchObject({ estado: 'rechazada', error: 'Ya la recibió otra persona' })
  })

  it('sin red se detiene y programa el reintento con espera creciente', async () => {
    const a = [rem(1), rem(2)]
    const mem = memoria(a)
    const enviar = vi.fn(async () => {
      throw new TypeError('Failed to fetch')
    })
    const r = await procesar(a, { usuarioId: 7, enviar, ...mem, ahora: 1000 })
    expect(r.detenida).toBe(true)
    expect(enviar).toHaveBeenCalledTimes(1) // la segunda espera su turno
    expect(mem.m.get(a[0].id)).toMatchObject({ intentos: 1, proximoIntento: 1000 + ESPERAS_SEG[0] * 1000 })
  })

  it('un 500 o un 401 tampoco se marcan como rechazo', async () => {
    for (const status of [500, 401, 429]) {
      const a = [rem(1)]
      const mem = memoria(a)
      await procesar(a, { usuarioId: 7, enviar: async () => Promise.reject(new ApiError(status)), ...mem })
      expect(mem.m.get(a[0].id).estado).toBe('pendiente')
    }
  })

  it('no envía acciones de otro usuario ni antes de su hora', async () => {
    const ajena = rem(1, 99)
    const esperando = { ...rem(2), proximoIntento: 5000 }
    const enviar = vi.fn()
    const r = await procesar([ajena, esperando], { usuarioId: 7, enviar, ...memoria([]), ahora: 1000 })
    expect(enviar).not.toHaveBeenCalled()
    expect(r.detenida).toBe(true)
  })
})

describe('sesión sin señal', () => {
  it('vale hasta la hora que dio el servidor', () => {
    const u = { sesion_vence: '2027-01-01T20:00:00Z' }
    expect(sesionVigente(u, Date.parse('2027-01-01T19:59:00Z'))).toBe(true)
    expect(sesionVigente(u, Date.parse('2027-01-01T20:01:00Z'))).toBe(false)
  })
})

describe('IndexedDB', () => {
  it('guarda la cola en orden de creación y la borra al salir', async () => {
    await colaGuardar(rem(2))
    await colaGuardar(rem(1))
    await guardarDato('paquete', { catalogo: [1] })
    expect((await colaListar()).map((a) => a.datos.id)).toEqual(['r1', 'r2'])
    await colaQuitar((await colaListar())[0].id)
    expect(await colaListar()).toHaveLength(1)
    await borrarTodo()
    expect(await colaListar()).toHaveLength(0)
    expect(await leerDato('paquete')).toBeNull()
  })

  it('pasa la cola vieja de localStorage sin perder remisiones', async () => {
    localStorage.setItem('ilux_cola', JSON.stringify([{ payload: { id: 'vieja', items: [{}] }, creada: '2026-12-01' }]))
    const n = await migrarDesdeLocalStorage((p, creada) => accionRemision(p, 7, creada))
    expect(n).toBe(1)
    expect((await colaListar())[0]).toMatchObject({ tipo: 'remision.guardar', datos: { id: 'vieja' } })
    expect(localStorage.getItem('ilux_cola')).toBeNull()
    await borrarTodo()
  })
})

// AUD-08 (auditoría 2): las acciones que dependen de una rechazada no se envían
describe('dependencias entre acciones de una misma solicitud', () => {
  const sol = (tipo, id, n, extra = {}) => ({
    id: `a${n}`,
    entidad: `solicitud:${id}`,
    tipo,
    ruta: tipo === 'solicitud.crear' ? '/solicitudes/' : `/solicitudes/${id}/`,
    metodo: 'POST',
    datos: { id },
    resumen: `${tipo} ${id}`,
    usuarioId: 7,
    creada: `2027-01-01T10:00:0${n}Z`,
    estado: 'pendiente',
    error: '',
    intentos: 0,
    proximoIntento: 0,
    ...extra,
  })

  it('crear rechazado: editar y enviar de esa solicitud quedan detenidos con la causa; otra solicitud sigue', async () => {
    const a = [
      sol('solicitud.crear', 'A', 1),
      sol('solicitud.editar', 'A', 2),
      sol('solicitud.crear', 'B', 3),
      sol('solicitud.enviar', 'A', 4),
    ]
    const mem = memoria(a)
    const enviadas = []
    const enviar = vi.fn(async (x) => {
      enviadas.push(x.id)
      if (x.id === 'a1') throw new ApiError(400, 'Elige un proyecto activo', 'validacion')
    })
    const r = await procesar(a, { usuarioId: 7, enviar, ...mem, ahora: 0 })
    expect(r).toEqual({ enviadas: 1, rechazadas: 1, bloqueadas: 2, detenida: false })
    expect(enviadas).toEqual(['a1', 'a3']) // nunca se mandó la edición ni el envío de A
    expect(mem.m.get('a2')).toMatchObject({ estado: 'bloqueada', bloqueadaPor: 'a1' })
    expect(mem.m.get('a2').error).toMatch(/solicitud.crear A.*Elige un proyecto activo/)
    expect(mem.m.get('a4')).toMatchObject({ estado: 'bloqueada', bloqueadaPor: 'a1' })
  })

  it('una cadena cortada en una vuelta anterior sigue cortada (al cerrar y abrir la app)', async () => {
    const a = [
      sol('solicitud.editar', 'A', 1, { estado: 'rechazada', error: 'La versión cambió', codigo: 'version' }),
      sol('solicitud.enviar', 'A', 2),
    ]
    const mem = memoria(a)
    const enviar = vi.fn()
    const r = await procesar(a, { usuarioId: 7, enviar, ...mem, ahora: 0 })
    expect(enviar).not.toHaveBeenCalled()
    expect(r.bloqueadas).toBe(1)
  })

  it('una cadena de otra cuenta no detiene la mía', async () => {
    const a = [
      sol('solicitud.crear', 'A', 1, { usuarioId: 9, estado: 'rechazada', error: 'x' }),
      sol('solicitud.editar', 'A', 2),
    ]
    const mem = memoria(a)
    const enviar = vi.fn()
    await procesar(a, { usuarioId: 7, enviar, ...mem, ahora: 0 })
    expect(enviar).toHaveBeenCalledTimes(1)
  })

  it('un fallo temporal no corta la cadena: para y reintenta con el mismo UUID', async () => {
    const a = [sol('solicitud.crear', 'A', 1), sol('solicitud.enviar', 'A', 2)]
    const mem = memoria(a)
    let n = 0
    const ids = []
    const enviar = vi.fn(async (x) => {
      ids.push(x.id)
      if (n++ === 0) throw new ApiError(503)
    })
    await procesar(a, { usuarioId: 7, enviar, ...mem, ahora: 0 })
    expect(mem.m.get('a2').estado).toBe('pendiente')
    await procesar([...mem.m.values()], { usuarioId: 7, enviar, ...mem, ahora: 10 ** 9 })
    expect(ids).toEqual(['a1', 'a1', 'a2'])
  })

  describe('AUD-135: un envío que siempre falla con 500 no detiene a los demás', () => {
    // El servidor falla siempre con lo de A; `vueltas` son los momentos en que se procesa la cola
    async function correr(acciones, falla, vueltas) {
      const mem = memoria(acciones)
      const enviados = []
      const enviar = vi.fn(async (x) => {
        enviados.push(x.id)
        const e = falla(x, enviados.filter((i) => i === x.id).length)
        if (e) throw e
      })
      const rs = []
      for (const ahora of vueltas) rs.push(await procesar([...mem.m.values()], { usuarioId: 7, enviar, ...mem, ahora }))
      return { mem, enviados, rs }
    }
    const cuatro = () => [
      sol('solicitud.crear', 'A', 1),
      sol('solicitud.crear', 'B', 2),
      sol('solicitud.enviar', 'A', 3),
      sol('solicitud.enviar', 'B', 4),
    ]
    const T = 10 ** 9
    const malaA = (x) => x.id === 'a1' && new ApiError(500, 'Error del servidor')

    it('al tercer 500 seguido salen los de otra solicitud, en orden; los de la misma esperan y nada va dos veces', async () => {
      const { mem, enviados, rs } = await correr(cuatro(), malaA, [0, T, 2 * T])
      expect(enviados).toEqual(['a1', 'a1', 'a1', 'a2', 'a4'])
      expect(rs.map((r) => r.enviadas)).toEqual([0, 0, 2])
      expect(rs.map((r) => r.detenida)).toEqual([true, true, false])
      expect([...mem.m.keys()]).toEqual(['a1', 'a3'])
      expect(mem.m.get('a3')).toMatchObject({ estado: 'pendiente', intentos: 0 })
      expect(estaAtascada(mem.m.get('a1'))).toBe(true)
    })

    it('el atascado conserva sus esperas: antes de su hora no se reintenta, pero lo nuevo de otra solicitud sale', async () => {
      const { mem, enviados } = await correr(cuatro(), malaA, [0, T, 2 * T])
      expect(mem.m.get('a1')).toMatchObject({ intentos: 3, proximoIntento: 2 * T + ESPERAS_SEG[2] * 1000 })
      enviados.length = 0
      const enviar = vi.fn(async (x) => enviados.push(x.id))
      const lista = [...mem.m.values(), sol('solicitud.crear', 'C', 5)]
      await procesar(lista, { usuarioId: 7, enviar, ...mem, ahora: 2 * T + 1000 })
      expect(enviados).toEqual(['a5'])
      // Cuando el servidor por fin lo recibe, salen él y los de su solicitud, en orden
      await procesar([...mem.m.values()], { usuarioId: 7, enviar, ...mem, ahora: 3 * T })
      expect(enviados).toEqual(['a5', 'a1', 'a3'])
      expect(mem.m.size).toBe(0)
    })

    it.each([0, 401, 408, 429, 503])('con %s la cola se detiene completa, aunque se repita', async (estado) => {
      const { enviados, rs } = await correr(cuatro(), () => new ApiError(estado), [0, T, 2 * T, 3 * T, 4 * T])
      expect(new Set(enviados)).toEqual(new Set(['a1']))
      expect(rs.every((r) => r.detenida)).toBe(true)
    })

    it('tienen que ser seguidos: un corte de señal en medio vuelve a contar desde cero', async () => {
      const falla = (x, n) => x.id === 'a1' && new ApiError(n === 3 ? 0 : 500)
      const { enviados } = await correr(cuatro(), falla, [0, T, 2 * T, 3 * T, 4 * T])
      expect(new Set(enviados)).toEqual(new Set(['a1']))
    })

    it('sin señal, con uno ya atascado, los demás tampoco se intentan uno por uno', async () => {
      const lista = cuatro()
      lista[0] = { ...lista[0], intentos: 3, fallos500: 3 }
      const { enviados } = await correr(lista, () => new ApiError(0), [0])
      expect(enviados).toEqual(['a1'])
    })
  })

  it('compatibilidad: acciones guardadas antes de AUD-08 (sin entidad) se agrupan por la solicitud', () => {
    const viejaCrear = { tipo: 'solicitud.crear', ruta: '/solicitudes/', datos: { id: 'X' } }
    const viejaEnviar = { tipo: 'solicitud.enviar', ruta: '/solicitudes/X/enviar/', datos: { version: 1 } }
    const viejaEditar = { tipo: 'solicitud.editar', ruta: '/solicitudes/X/', datos: { version: 1 } }
    expect([entidadDe(viejaCrear), entidadDe(viejaEnviar), entidadDe(viejaEditar)]).toEqual([
      'solicitud:X',
      'solicitud:X',
      'solicitud:X',
    ])
    expect(entidadDe({ id: 'r', tipo: 'remision.guardar', datos: { id: 'R1' } })).toBe('remision:R1')
    expect(entidadDe({ id: 'z', tipo: 'otra' })).toBe('accion:z')
  })
})
