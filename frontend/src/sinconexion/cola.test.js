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
import { accionRemision, ESPERAS_SEG, procesar, sesionVigente } from './cola.js'

class ApiError extends Error {
  constructor(status, msg = 'x') {
    super(msg)
    this.status = status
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
  it('envía en orden y quita lo enviado', async () => {
    const a = [rem(1), rem(2)]
    const mem = memoria(a)
    const orden = []
    const r = await procesar(a, { usuarioId: 7, enviar: async (x) => orden.push(x.datos.id), ...mem })
    expect(r).toEqual({ enviadas: 2, rechazadas: 0, detenida: false })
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
    expect(r).toEqual({ enviadas: 1, rechazadas: 1, detenida: false })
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
