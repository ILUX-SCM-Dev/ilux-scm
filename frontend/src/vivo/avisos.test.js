import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { conectarAvisos, ESPERAS_RECONEXION_SEG, urlAvisos } from './avisos.js'

// WebSocket de mentira: se controla desde la prueba
class SocketFalso {
  static todos = []
  constructor(url) {
    this.url = url
    this.readyState = 0
    this.enviados = []
    SocketFalso.todos.push(this)
  }
  send(m) {
    this.enviados.push(JSON.parse(m))
  }
  close() {
    this.readyState = 3
  }
  abrir() {
    this.readyState = 1
    this.onopen?.()
  }
  recibir(m) {
    this.onmessage?.({ data: JSON.stringify(m) })
  }
  caer(code = 1006) {
    this.readyState = 3
    this.onclose?.({ code })
  }
}

describe('canal en vivo (#66)', () => {
  beforeEach(() => {
    SocketFalso.todos = []
    vi.useFakeTimers()
  })
  afterEach(() => vi.useRealTimers())

  it('usa wss con https y ws con http', () => {
    expect(urlAvisos({ protocol: 'https:', host: 'scm.ejemplo.co' })).toBe('wss://scm.ejemplo.co/ws/avisos/')
    expect(urlAvisos({ protocol: 'http:', host: 'localhost:5173' })).toBe('ws://localhost:5173/ws/avisos/')
  })

  it('entrega los avisos, ignora pong y basura, y manda ping', () => {
    const alAviso = vi.fn()
    conectarAvisos({ alAviso, url: 'ws://x', Socket: SocketFalso })
    const s = SocketFalso.todos[0]
    s.abrir()
    s.recibir({ tipo: 'solicitud.enviada', id: 'u1' })
    s.recibir({ tipo: 'pong' })
    s.onmessage({ data: 'no es json' })
    expect(alAviso.mock.calls).toEqual([[{ tipo: 'solicitud.enviada', id: 'u1' }]])
    vi.advanceTimersByTime(25000)
    expect(s.enviados).toEqual([{ tipo: 'ping' }])
  })

  it('se reconecta con esperas crecientes y avisa cada conexión', async () => {
    const alConectar = vi.fn()
    conectarAvisos({ alConectar, url: 'ws://x', Socket: SocketFalso, azar: () => 0 })
    SocketFalso.todos[0].abrir()
    const esperas = []
    for (let i = 0; i < ESPERAS_RECONEXION_SEG.length + 1; i++) {
      const antes = SocketFalso.todos.length
      SocketFalso.todos.at(-1).caer()
      let s = 0
      while (SocketFalso.todos.length === antes) {
        await vi.advanceTimersByTimeAsync(1000)
        s += 1
      }
      esperas.push(s)
    }
    expect(esperas).toEqual([...ESPERAS_RECONEXION_SEG, ESPERAS_RECONEXION_SEG.at(-1)])
    SocketFalso.todos.at(-1).abrir() // al conectar de nuevo, la espera vuelve a empezar
    SocketFalso.todos.at(-1).caer()
    await vi.advanceTimersByTimeAsync(ESPERAS_RECONEXION_SEG[0] * 1000)
    expect(alConectar).toHaveBeenCalledTimes(2)
  })

  it('avisa cuando el canal se cae (para mostrarlo en la cabecera)', () => {
    const alCaer = vi.fn()
    conectarAvisos({ alCaer, url: 'ws://x', Socket: SocketFalso, azar: () => 0 })
    SocketFalso.todos[0].abrir()
    SocketFalso.todos[0].caer()
    expect(alCaer).toHaveBeenCalledTimes(1)
  })

  it('sin sesión o sesión cerrada por el servidor: no reintenta', () => {
    const alFin = vi.fn()
    conectarAvisos({ alFin, url: 'ws://x', Socket: SocketFalso })
    SocketFalso.todos[0].caer(4403)
    vi.advanceTimersByTime(60000)
    expect(SocketFalso.todos).toHaveLength(1)
    expect(alFin).toHaveBeenCalledWith(4403)
  })

  it('si la sesión venció (la API dice que no), deja de reintentar', async () => {
    const alFin = vi.fn()
    conectarAvisos({ alFin, antesDeReconectar: async () => false, url: 'ws://x', Socket: SocketFalso, azar: () => 0 })
    SocketFalso.todos[0].caer() // rechazo del saludo: el navegador no da código
    await vi.advanceTimersByTimeAsync(60000)
    expect(SocketFalso.todos).toHaveLength(1)
    expect(alFin).toHaveBeenCalledWith(0)
  })

  it('sin señal para preguntar, sigue intentando', async () => {
    const antes = vi.fn(async () => {
      throw new TypeError('Failed to fetch')
    })
    conectarAvisos({ antesDeReconectar: antes, url: 'ws://x', Socket: SocketFalso, azar: () => 0 })
    SocketFalso.todos[0].caer()
    await vi.advanceTimersByTimeAsync(1000)
    expect(SocketFalso.todos).toHaveLength(2)
  })

  it('cerrar() no deja reconexiones pendientes', () => {
    const cerrar = conectarAvisos({ url: 'ws://x', Socket: SocketFalso })
    cerrar()
    SocketFalso.todos[0].caer()
    vi.advanceTimersByTime(60000)
    expect(SocketFalso.todos).toHaveLength(1)
  })
})
