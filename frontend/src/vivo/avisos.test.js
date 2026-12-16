import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { conectarAvisos, ESPERA_PONG_SEG, ESPERAS_RECONEXION_SEG, PING_SEG, urlAvisos } from './avisos.js'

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

// AUD-09 (auditoría 2): conexiones que parecen abiertas pero ya no responden
describe('latido del canal', () => {
  class Doc extends EventTarget {
    visibilityState = 'visible'
  }
  let doc, win
  beforeEach(() => {
    SocketFalso.todos = []
    vi.useFakeTimers()
    doc = new Doc()
    win = new EventTarget()
  })
  afterEach(() => vi.useRealTimers())
  const abrirCanal = (extra = {}) =>
    conectarAvisos({ url: 'ws://x', Socket: SocketFalso, azar: () => 0, doc, win, ...extra })
  const activos = () => SocketFalso.todos.filter((s) => s.onmessage)

  it('sin pong en el plazo: la da por muerta, avisa la caída y reconecta', async () => {
    const alCaer = vi.fn()
    const alConectar = vi.fn()
    abrirCanal({ alCaer, alConectar })
    SocketFalso.todos[0].abrir()
    await vi.advanceTimersByTimeAsync(PING_SEG * 1000)
    expect(SocketFalso.todos[0].enviados).toEqual([{ tipo: 'ping' }])
    await vi.advanceTimersByTimeAsync(ESPERA_PONG_SEG * 1000) // el servidor nunca contestó
    expect(alCaer).toHaveBeenCalledTimes(1)
    expect(SocketFalso.todos[0].readyState).toBe(3)
    await vi.advanceTimersByTimeAsync(ESPERAS_RECONEXION_SEG[0] * 1000)
    expect(SocketFalso.todos).toHaveLength(2)
    SocketFalso.todos[1].abrir()
    expect(alConectar).toHaveBeenCalledTimes(2)
    expect(activos()).toEqual([SocketFalso.todos[1]]) // el viejo quedó suelto: sin conexiones duplicadas
  })

  it('con pong a tiempo la conexión sigue (y cualquier aviso cuenta como señal de vida)', async () => {
    const alCaer = vi.fn()
    abrirCanal({ alCaer })
    const s = SocketFalso.todos[0]
    s.abrir()
    const casi = (ESPERA_PONG_SEG - 1) * 1000 // contesta justo antes de que venza el plazo
    for (let i = 0; i < 4; i++) {
      await vi.advanceTimersByTimeAsync(i === 0 ? PING_SEG * 1000 : PING_SEG * 1000 - casi) // llega el ping
      await vi.advanceTimersByTimeAsync(casi)
      if (i % 2) s.recibir({ tipo: 'pong' })
      else s.recibir({ tipo: 'catalogo.cambio', id: '*' })
    }
    await vi.advanceTimersByTimeAsync(ESPERA_PONG_SEG * 1000)
    expect(alCaer).not.toHaveBeenCalled()
    expect(SocketFalso.todos).toHaveLength(1)
  })

  it('al volver a la pestaña tras suspender: si el socket murió, reconecta ya; si vive, lo comprueba', async () => {
    abrirCanal()
    SocketFalso.todos[0].abrir()
    // El celular se suspendió: el navegador no avisó el cierre, pero el socket ya no está abierto
    SocketFalso.todos[0].readyState = 3
    doc.dispatchEvent(new Event('visibilitychange'))
    await vi.advanceTimersByTimeAsync(0)
    expect(SocketFalso.todos).toHaveLength(2)
    SocketFalso.todos[1].abrir()
    doc.dispatchEvent(new Event('visibilitychange'))
    expect(SocketFalso.todos[1].enviados).toEqual([{ tipo: 'ping' }]) // vivo en apariencia: se comprueba
  })

  it('en segundo plano no fuerza nada; al recuperar la red reconecta en el acto', async () => {
    abrirCanal()
    SocketFalso.todos[0].caer()
    doc.visibilityState = 'hidden'
    doc.dispatchEvent(new Event('visibilitychange'))
    expect(SocketFalso.todos).toHaveLength(1)
    win.dispatchEvent(new Event('online')) // sigue oculta: espera su turno normal
    expect(SocketFalso.todos).toHaveLength(1)
    doc.visibilityState = 'visible'
    win.dispatchEvent(new Event('online'))
    await vi.advanceTimersByTimeAsync(0)
    expect(SocketFalso.todos).toHaveLength(2)
    await vi.advanceTimersByTimeAsync(60000)
    expect(SocketFalso.todos).toHaveLength(2) // la reconexión programada antes no abrió otra
  })

  it('un cierre final por autenticación no se reabre al volver a la pestaña', async () => {
    const alFin = vi.fn()
    abrirCanal({ alFin })
    SocketFalso.todos[0].caer(4401)
    doc.dispatchEvent(new Event('visibilitychange'))
    win.dispatchEvent(new Event('online'))
    await vi.advanceTimersByTimeAsync(60000)
    expect(SocketFalso.todos).toHaveLength(1)
    expect(alFin).toHaveBeenCalledWith(4401)
  })

  it('cerrar() limpia intervalos, temporizadores y escuchas', async () => {
    const cerrar = abrirCanal()
    SocketFalso.todos[0].abrir()
    cerrar()
    expect(vi.getTimerCount()).toBe(0)
    doc.dispatchEvent(new Event('visibilitychange'))
    win.dispatchEvent(new Event('online'))
    expect(SocketFalso.todos).toHaveLength(1)
  })
})
