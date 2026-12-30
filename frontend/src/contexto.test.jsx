import { act, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { AppProvider, useApp } from './contexto.jsx'
import Pendientes from './paginas/Pendientes.jsx'
import { borrarTodo, colaGuardar, colaListar, guardarDato, leerDato } from './sinconexion/almacen.js'
import { accionRemision } from './sinconexion/cola.js'

// AUD-02: en un celular compartido cada cuenta ve, cuenta y descarta solo SUS acciones pendientes.
const A = { id: 1, username: 'ana', permisos: [] }
const B = { id: 2, username: 'beto', permisos: [] }
const accion = (u, n) => accionRemision({ id: `rem-${u.id}-${n}`, items: [{}] }, u.id, `2027-01-0${n}T10:00:00Z`)

let ctx
function Espia() {
  ctx = useApp()
  return null
}
function montar(user) {
  localStorage.setItem('ilux_user', JSON.stringify(user))
  return render(
    <MemoryRouter>
      <AppProvider>
        <Espia />
        <Pendientes />
      </AppProvider>
    </MemoryRouter>,
  )
}

beforeEach(async () => {
  localStorage.clear()
  await borrarTodo()
  // Sin servidor: toda petición falla como si no hubiera red
  vi.stubGlobal(
    'fetch',
    vi.fn(() => Promise.reject(new TypeError('Failed to fetch'))),
  )
})
afterEach(() => vi.unstubAllGlobals())

describe('cola por usuario (AUD-02)', () => {
  it('B no ve, no cuenta ni descarta lo que A dejó pendiente al vencer su sesión', async () => {
    await colaGuardar(accion(A, 1))
    montar(B)
    expect(await screen.findByText('No hay nada pendiente')).toBeInTheDocument()
    await waitFor(() => expect(ctx.pendientes).toBe(0))
    expect(ctx.cola).toEqual([])
    expect(await screen.findByText(/1 acción de otra cuenta/)).toBeInTheDocument() // la cola se lee después
    await act(() => ctx.descartarCola(accion(A, 1).id))
    const todas = await colaListar()
    expect(todas.map((a) => a.usuarioId)).toEqual([A.id]) // sigue ahí: no era de B
  })

  it('cuando A vuelve a entrar ve sus pendientes', async () => {
    const a = accion(A, 1)
    await colaGuardar(a)
    await colaGuardar(accion(B, 2))
    montar(A)
    await waitFor(() => expect(ctx.cola.map((x) => x.id)).toEqual([a.id]))
    expect(screen.getByText(/Remisión firmada/)).toBeInTheDocument()
  })

  it('el cierre voluntario de B borra su copia y sus acciones, no las de A', async () => {
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    await colaGuardar(accion(A, 1))
    await colaGuardar(accion(B, 2))
    await guardarDato('paquete', { catalogo: [{ codigo: 'X' }] })
    montar(B)
    await waitFor(() => expect(ctx.pendientes).toBe(1))
    await act(() => ctx.salir())
    expect((await colaListar()).map((a) => a.usuarioId)).toEqual([A.id])
    expect(await leerDato('paquete')).toBeNull()
    expect(ctx.user).toBeNull()
  })

  it('una respuesta vieja del servidor no vuelve a llenar datos después de salir', async () => {
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    let soltar
    const lenta = new Promise((r) => (soltar = r))
    vi.stubGlobal(
      'fetch',
      vi.fn((url) => {
        if (String(url).includes('/sincronizacion/paquete/'))
          return lenta.then(
            () =>
              new Response(JSON.stringify({ catalogo: [{ codigo: 'VIEJO' }], proyectos: [], unidades: [] }), {
                status: 200,
                headers: { 'content-type': 'application/json' },
              }),
          )
        return Promise.reject(new TypeError('Failed to fetch'))
      }),
    )
    montar(B)
    await waitFor(() => expect(ctx.user?.id).toBe(B.id))
    await act(() => ctx.salir())
    await act(async () => soltar())
    await new Promise((r) => setTimeout(r, 20))
    expect(ctx.maestros.catalogo).toEqual([])
    expect(await leerDato('paquete')).toBeNull()
  })

  it('si otra pestaña cambia de cuenta, esta pestaña también', async () => {
    await colaGuardar(accion(A, 1))
    montar(B)
    await waitFor(() => expect(ctx.user.id).toBe(B.id))
    localStorage.setItem('ilux_user', JSON.stringify(A))
    await act(async () => window.dispatchEvent(new StorageEvent('storage', { key: 'ilux_user' })))
    await waitFor(() => expect(ctx.cola).toHaveLength(1))
    expect(ctx.user.id).toBe(A.id)
    localStorage.removeItem('ilux_user')
    await act(async () => window.dispatchEvent(new StorageEvent('storage', { key: 'ilux_user' })))
    expect(ctx.user).toBeNull()
    expect(ctx.cola).toEqual([])
  })

  it('al salir, el aviso cuenta solo las pendientes propias', async () => {
    const confirmar = vi.spyOn(window, 'confirm').mockReturnValue(false)
    await colaGuardar(accion(A, 1))
    montar(B)
    await waitFor(() => expect(ctx.user?.id).toBe(B.id))
    await act(() => ctx.salir())
    expect(confirmar).not.toHaveBeenCalled() // B no tiene nada pendiente: sale sin preguntar
    expect((await colaListar()).length).toBe(1)
  })
})

describe('Pendientes', () => {
  it('descartar pide confirmación y quita solo la propia', async () => {
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    await colaGuardar(accion(B, 2))
    montar(B)
    await userEvent.click(await screen.findByRole('button', { name: 'Descartar' }))
    await waitFor(() => expect(ctx.cola).toEqual([]))
  })
})

describe('ejecutarAccion: hace la acción ya o la deja en la cola (#31)', () => {
  const accion = (u, n) => ({
    id: `acc-${n}`,
    tipo: 'solicitud.crear',
    ruta: '/solicitudes/',
    metodo: 'POST',
    datos: { id: `sol-${n}` },
    resumen: 'x',
    usuarioId: u.id,
    creada: '2030-01-01T10:00:00Z',
    estado: 'pendiente',
    error: '',
    intentos: 0,
    proximoIntento: 0,
  })
  const responder = (status, cuerpo) =>
    vi.fn(() =>
      Promise.resolve(
        new Response(JSON.stringify(cuerpo), { status, headers: { 'content-type': 'application/json' } }),
      ),
    )

  it('con señal y sin pendientes responde el servidor', async () => {
    const ok = responder(201, { version: 1 })
    vi.stubGlobal(
      'fetch',
      vi.fn((url, o) => (String(url).includes('/solicitudes/') ? ok(url, o) : Promise.reject(new TypeError('x')))),
    )
    montar(B)
    await waitFor(() => expect(ctx.user?.id).toBe(B.id))
    const r = await act(() => ctx.ejecutarAccion(accion(B, 1)))
    expect(r).toEqual({ datos: { version: 1 } })
    expect(await colaListar()).toEqual([])
  })

  it('si falla la red queda en la cola con el mismo UUID', async () => {
    montar(B)
    await waitFor(() => expect(ctx.user?.id).toBe(B.id))
    const r = await act(() => ctx.ejecutarAccion(accion(B, 1)))
    expect(r).toEqual({ encolada: true })
    expect((await colaListar()).map((a) => a.id)).toEqual(['acc-1'])
  })

  it('un rechazo por una regla se lanza y no se encola', async () => {
    const mal = responder(400, { detail: 'Elige el proyecto', codigo: 'validacion' })
    vi.stubGlobal(
      'fetch',
      vi.fn((url, o) => (String(url).includes('/solicitudes/') ? mal(url, o) : Promise.reject(new TypeError('x')))),
    )
    montar(B)
    await waitFor(() => expect(ctx.user?.id).toBe(B.id))
    await expect(act(() => ctx.ejecutarAccion(accion(B, 1)))).rejects.toMatchObject({ codigo: 'validacion' })
    expect(await colaListar()).toEqual([])
  })

  it('si ya hay pendientes propias va detrás de ellas, sin saltarse el orden', async () => {
    await colaGuardar({ ...accion(B, 0), proximoIntento: Date.now() + 600000 })
    const r201 = responder(201, {})
    const f = vi.fn((url, o) =>
      String(url).includes('/solicitudes/') ? r201(url, o) : Promise.reject(new TypeError('Failed to fetch')),
    )
    vi.stubGlobal('fetch', f)
    montar(B)
    await waitFor(() => expect(ctx.user?.id).toBe(B.id))
    const llamadasAntes = f.mock.calls.filter(([u]) => String(u).includes('/solicitudes/')).length
    const r = await act(() => ctx.ejecutarAccion(accion(B, 1)))
    expect(r).toEqual({ encolada: true })
    expect(f.mock.calls.filter(([u]) => String(u).includes('/solicitudes/')).length).toBe(llamadasAntes)
    expect((await colaListar()).map((a) => a.id)).toEqual(['acc-0', 'acc-1'])
  })
})

describe('avisos en vivo en la app (#66)', () => {
  class Ws {
    static ultimo = null
    constructor() {
      Ws.ultimo = this
      this.readyState = 1
    }
    send() {}
    close() {}
  }
  const json = (cuerpo) =>
    Promise.resolve(
      new Response(JSON.stringify(cuerpo), { status: 200, headers: { 'content-type': 'application/json' } }),
    )

  it('al conectar pide las notificaciones; un aviso dirigido las vuelve a pedir y uno de catálogo refresca la copia', async () => {
    vi.stubGlobal('WebSocket', Ws)
    const urls = []
    vi.stubGlobal(
      'fetch',
      vi.fn((url) => {
        urls.push(String(url))
        if (String(url).includes('/notificaciones/')) return json({ no_leidas: 2, results: [] })
        if (String(url).includes('/sincronizacion/paquete/')) return json({ catalogo: [], proyectos: [], unidades: [] })
        return Promise.reject(new TypeError('x'))
      }),
    )
    const avisos = []
    window.addEventListener('ilux:aviso', (e) => avisos.push(e.detail.tipo))
    montar(B)
    await waitFor(() => expect(Ws.ultimo).not.toBeNull())
    await act(async () => Ws.ultimo.onopen())
    await waitFor(() => expect(ctx.notificaciones.no_leidas).toBe(2))
    const cuenta = (parte) => urls.filter((u) => u.includes(parte)).length
    const notifAntes = cuenta('/notificaciones/')
    const paqueteAntes = cuenta('/sincronizacion/paquete/')
    await act(async () => Ws.ultimo.onmessage({ data: JSON.stringify({ tipo: 'solicitud.devuelta', id: 'u1' }) }))
    await waitFor(() => expect(cuenta('/notificaciones/')).toBe(notifAntes + 1))
    await act(async () => Ws.ultimo.onmessage({ data: JSON.stringify({ tipo: 'catalogo.cambio', id: '*' }) }))
    await waitFor(() => expect(cuenta('/sincronizacion/paquete/')).toBe(paqueteAntes + 1))
    expect(avisos).toEqual(['solicitud.devuelta', 'catalogo.cambio'])
    // Al reconectar se recupera lo perdido y las pantallas reciben "reconexion"
    await act(async () => Ws.ultimo.onopen())
    await waitFor(() => expect(avisos).toContain('reconexion'))
  })

  describe('AUD-133: la campana de quien recibe en la obra', () => {
    let urls
    const cuenta = (parte) => urls.filter((u) => u.includes(parte)).length
    const aviso = (tipo) => act(async () => Ws.ultimo.onmessage({ data: JSON.stringify({ tipo, id: 'r1' }) }))
    async function abrirApp() {
      Ws.ultimo = null
      urls = []
      vi.stubGlobal('WebSocket', Ws)
      vi.stubGlobal(
        'fetch',
        vi.fn((url) => {
          urls.push(String(url))
          if (String(url).includes('/notificaciones/')) return json({ no_leidas: urls.length, results: [] })
          if (String(url).includes('/paquete/')) return json({ catalogo: [], proyectos: [], unidades: [] })
          return Promise.reject(new TypeError('x'))
        }),
      )
      montar({ ...B, permisos: ['remision.recibir'] })
      await waitFor(() => expect(Ws.ultimo).not.toBeNull())
      await act(async () => Ws.ultimo.onopen())
      await waitFor(() => expect([cuenta('/notificaciones/'), cuenta('/paquete/')]).toEqual([1, 1]))
    }

    it.each(['despachada', 'pendiente_entrega', 'modificada', 'anulada', 'recibida', 'recibida_novedades', 'generada'])(
      'remision.%s cambia la campana y la copia del celular',
      async (que) => {
        await abrirApp()
        await aviso(`remision.${que}`)
        await waitFor(() => expect([cuenta('/notificaciones/'), cuenta('/paquete/')]).toEqual([2, 2]))
      },
    )

    it('remision.cambio solo actualiza la copia, y varios avisos seguidos no repiten peticiones', async () => {
      await abrirApp()
      await aviso('remision.cambio')
      await waitFor(() => expect(cuenta('/paquete/')).toBe(2))
      expect(cuenta('/notificaciones/')).toBe(1)
      for (let i = 0; i < 5; i++) await aviso('remision.despachada')
      await waitFor(() => expect(cuenta('/notificaciones/')).toBe(2)) // los demás van juntos en una sola, después
      expect(cuenta('/paquete/')).toBe(2)
    })
  })

  it('AUD-73: una remisión que cambia mientras baja el paquete también queda en el celular', async () => {
    vi.stubGlobal('WebSocket', Ws)
    const bajadas = []
    vi.stubGlobal(
      'fetch',
      vi.fn((url) => {
        if (String(url).includes('/notificaciones/')) return json({ no_leidas: 0, results: [] })
        if (!String(url).includes('/sincronizacion/paquete/')) return Promise.reject(new TypeError('x'))
        return new Promise((r) =>
          bajadas.push((ids) =>
            r(json({ catalogo: [], proyectos: [], unidades: [], remisiones: ids.map((id) => ({ id })) })),
          ),
        )
      }),
    )
    montar({ ...B, permisos: ['remision.recibir'] })
    await waitFor(() => expect(bajadas.length).toBe(1)) // la de entrar, que va lenta
    await act(async () => Ws.ultimo.onopen())
    // El servidor ya leyó las remisiones de esa bajada cuando almacén despacha otra. Llegan varios avisos
    for (const id of ['r2', 'r3', 'r4'])
      await act(async () => Ws.ultimo.onmessage({ data: JSON.stringify({ tipo: 'remision.cambio', id }) }))
    await act(async () => bajadas[0](['r1']))
    await waitFor(() => expect(bajadas.length).toBe(2)) // una más, no tres
    await act(async () => bajadas[1](['r1', 'r2', 'r3', 'r4']))
    await waitFor(() => expect(ctx.maestros.remisiones).toHaveLength(4))
  })

  it('AUD-81: el catálogo que no cambió no vuelve a bajar y se conserva', async () => {
    vi.stubGlobal('WebSocket', Ws)
    const pedidas = []
    const respuestas = [
      { catalogo: [{ codigo: 'A' }], catalogo_huella: 'h1', remisiones: [] },
      { catalogo: null, catalogo_huella: 'h1', remisiones: [{ id: 'r1' }] },
      { catalogo: [{ codigo: 'A' }, { codigo: 'B' }], catalogo_huella: 'h2', remisiones: [] },
    ]
    vi.stubGlobal(
      'fetch',
      vi.fn((url) => {
        if (String(url).includes('/notificaciones/')) return json({ no_leidas: 0, results: [] })
        if (!String(url).includes('/sincronizacion/paquete/')) return Promise.reject(new TypeError('x'))
        pedidas.push(String(url).split('/paquete/')[1])
        return json({ proyectos: [], unidades: [], ...respuestas[pedidas.length - 1] })
      }),
    )
    montar(B)
    await waitFor(() => expect(ctx.maestros.catalogo).toHaveLength(1))
    await act(async () => void (await ctx.cargarMaestros()))
    expect(ctx.maestros.remisiones).toEqual([{ id: 'r1' }]) // lo demás sí se actualiza
    expect(ctx.maestros.catalogo).toEqual([{ codigo: 'A' }])
    expect((await leerDato('paquete')).catalogo).toEqual([{ codigo: 'A' }]) // sirve sin señal
    await act(async () => void (await ctx.cargarMaestros()))
    expect(ctx.maestros.catalogo).toHaveLength(2)
    expect(pedidas).toEqual(['', '?catalogo=h1', '?catalogo=h1'])
  })

  it('sin sesión no abre el canal', async () => {
    vi.stubGlobal('WebSocket', Ws)
    Ws.ultimo = null
    localStorage.clear()
    render(
      <MemoryRouter>
        <AppProvider>
          <Espia />
        </AppProvider>
      </MemoryRouter>,
    )
    await new Promise((r) => setTimeout(r, 20))
    expect(Ws.ultimo).toBeNull()
  })
})

describe('cadenas detenidas y recuperación (AUD-08, AUD-11)', () => {
  const caida = (u, id, n, extra = {}) => ({
    id: `c${n}`,
    entidad: `solicitud:${id}`,
    tipo: 'solicitud.crear',
    ruta: '/solicitudes/',
    metodo: 'POST',
    datos: {
      id,
      proyecto: 7,
      fecha_requerida: '2030-01-01',
      elementos: [{ material: 1, cantidad: '2', observacion: '' }],
      observaciones: 'lo que escribí sin señal',
    },
    resumen: `Solicitud ${id}`,
    usuarioId: u.id,
    creada: `2030-01-01T10:00:0${n}Z`,
    estado: 'rechazada',
    error: 'Ese proyecto está archivado',
    intentos: 0,
    proximoIntento: 0,
    ...extra,
  })

  it('no acepta otra acción encima de una solicitud con una acción rechazada', async () => {
    await colaGuardar(caida(B, 'S1', 1))
    montar(B)
    await waitFor(() => expect(ctx.user?.id).toBe(B.id))
    const nueva = { ...caida(B, 'S1', 2), id: 'nueva', estado: 'pendiente', tipo: 'solicitud.enviar' }
    await expect(act(() => ctx.ejecutarAccion(nueva))).rejects.toMatchObject({ codigo: 'cadena_detenida' })
    expect((await colaListar()).map((a) => a.id)).toEqual(['c1'])
  })

  it('si no se puede guardar en la cola, falla con un error claro (nunca "encolada")', async () => {
    montar(B)
    await waitFor(() => expect(ctx.user?.id).toBe(B.id))
    const almacen = await import('./sinconexion/almacen.js')
    const espia = vi.spyOn(almacen, 'colaGuardar').mockRejectedValueOnce(new Error('QuotaExceededError'))
    const a = { ...caida(B, 'S2', 1), estado: 'pendiente', id: 'z1' }
    await expect(act(() => ctx.ejecutarAccion(a))).rejects.toThrow(/No se pudo guardar en este celular/)
    espia.mockRestore()
  })

  it('recuperar: con la versión del servidor y lo escrito localmente; después quita la cadena de la cola', async () => {
    await colaGuardar(caida(B, 'S3', 1))
    await colaGuardar({
      ...caida(B, 'S3', 2),
      id: 'c2',
      tipo: 'solicitud.enviar',
      estado: 'bloqueada',
      datos: { version: 1 },
    })
    await colaGuardar({ ...caida(B, 'OTRA', 3), id: 'c3' })
    vi.stubGlobal(
      'fetch',
      vi.fn((url) =>
        String(url).includes('/solicitudes/S3/')
          ? Promise.resolve(
              new Response(JSON.stringify({ detail: 'No existe', codigo: 'not_found' }), {
                status: 404,
                headers: { 'content-type': 'application/json' },
              }),
            )
          : Promise.reject(new TypeError('x')),
      ),
    )
    montar(B)
    await waitFor(() => expect(ctx.user?.id).toBe(B.id))
    const aviso = await act(() => ctx.recuperarCadena('solicitud:S3'))
    expect(aviso).toMatch(/Ese proyecto está archivado/)
    const form = await leerDato('solicitud_en_curso_2')
    expect(form).toMatchObject({
      id: 'S3',
      version: null,
      proyecto: 7,
      observaciones: 'lo que escribí sin señal',
      sinGuardar: true,
    })
    expect(form.elementos[0]).toMatchObject({ material: 1, cantidad: 2 })
    expect((await colaListar()).map((a) => a.id)).toEqual(['c3']) // la otra solicitud sigue en la cola
  })

  it('recuperar sin señal no toca nada', async () => {
    await colaGuardar(caida(B, 'S4', 1))
    montar(B)
    await waitFor(() => expect(ctx.user?.id).toBe(B.id))
    await expect(act(() => ctx.recuperarCadena('solicitud:S4'))).rejects.toMatchObject({ status: 0 })
    expect((await colaListar()).map((a) => a.id)).toEqual(['c1'])
  })
})

describe('recuperación al volver la red y notificaciones (AUD-10, AUD-12)', () => {
  class Ws {
    static todos = []
    constructor() {
      Ws.todos.push(this)
      this.readyState = 0
    }
    send() {}
    close() {
      this.readyState = 3
    }
  }
  const json = (cuerpo) =>
    Promise.resolve(
      new Response(JSON.stringify(cuerpo), { status: 200, headers: { 'content-type': 'application/json' } }),
    )
  const abrir = async (s) => {
    s.readyState = 1
    await act(async () => s.onopen())
  }

  it('online → offline → online: la conexión nueva cuenta como reconexión (refresca pantallas y copia)', async () => {
    Ws.todos = []
    vi.stubGlobal('WebSocket', Ws)
    const urls = []
    vi.stubGlobal(
      'fetch',
      vi.fn((url) => {
        urls.push(String(url))
        if (String(url).includes('/notificaciones/')) return json({ no_leidas: 0, results: [] })
        if (String(url).includes('/paquete/')) return json({ catalogo: [], proyectos: [], unidades: [] })
        return Promise.reject(new TypeError('x'))
      }),
    )
    const avisos = []
    const f = (e) => avisos.push(e.detail.tipo)
    window.addEventListener('ilux:aviso', f)
    montar(B)
    await waitFor(() => expect(Ws.todos.length).toBe(1))
    await abrir(Ws.todos[0])
    expect(avisos).not.toContain('reconexion') // la primera conexión no es reconexión
    await act(async () => window.dispatchEvent(new Event('offline')))
    await act(async () => window.dispatchEvent(new Event('online')))
    await waitFor(() => expect(Ws.todos.length).toBe(2))
    await abrir(Ws.todos[1])
    await waitFor(() => expect(avisos).toContain('reconexion'))
    window.removeEventListener('ilux:aviso', f)
  })

  it('#55: al volver la señal dice cuántos avisos llegaron mientras tanto (no en la primera conexión)', async () => {
    Ws.todos = []
    vi.stubGlobal('WebSocket', Ws)
    const n = (id, leida_en = null) => ({ id, tipo: 'solicitud.enviada', objeto_id: 's', texto: 't', leida_en })
    let lista = [n(1), n(2, '2030-01-01T00:00:00Z')] // ya estaban: uno sin leer y uno leído
    vi.stubGlobal(
      'fetch',
      vi.fn((url) => {
        if (String(url).includes('/notificaciones/')) return json({ no_leidas: 1, results: lista })
        if (String(url).includes('/paquete/')) return json({ catalogo: [], proyectos: [], unidades: [] })
        return Promise.reject(new TypeError('x'))
      }),
    )
    montar(B)
    await waitFor(() => expect(Ws.todos.length).toBe(1))
    await abrir(Ws.todos[0])
    await waitFor(() => expect(ctx.notificaciones.results).toHaveLength(2))
    expect(ctx.toast).toBeNull() // lo que ya había no es «llegó sin señal»
    // Sin señal llegan dos avisos; uno de ellos ya se leyó en otro equipo
    lista = [n(4), n(3, '2030-01-02T00:00:00Z'), ...lista]
    await act(async () => window.dispatchEvent(new Event('offline')))
    await act(async () => window.dispatchEvent(new Event('online')))
    await waitFor(() => expect(Ws.todos.length).toBe(2))
    await abrir(Ws.todos[1])
    await waitFor(() => expect(ctx.toast?.texto).toBe('Mientras no tenías señal llegó 1 aviso. Míralo en la campana.'))
  })

  it('una respuesta vieja de notificaciones no pisa una más nueva', async () => {
    Ws.todos = []
    vi.stubGlobal('WebSocket', Ws)
    const respuestas = []
    vi.stubGlobal(
      'fetch',
      vi.fn((url) => {
        if (String(url).includes('/notificaciones/leer/')) return json({ marcadas: 1 })
        if (String(url).includes('/notificaciones/'))
          return new Promise((r) => respuestas.push((cuerpo) => r(json(cuerpo))))
        return Promise.reject(new TypeError('x'))
      }),
    )
    montar(B)
    await waitFor(() => expect(ctx.user?.id).toBe(B.id))
    respuestas.length = 0
    let p1, p2
    act(() => {
      p1 = ctx.cargarNotificaciones()
      p2 = ctx.cargarNotificaciones()
    })
    await waitFor(() => expect(respuestas.length).toBe(2))
    await act(async () => {
      respuestas[1]({ no_leidas: 3, results: [] }) // la más nueva llega primero
      await p2
      respuestas[0]({ no_leidas: 1, results: [] }) // la vieja llega tarde
      await p1
    })
    expect(ctx.notificaciones.no_leidas).toBe(3)
  })

  it('marcar como leída actualiza en el acto y una carga anterior en camino no la revive', async () => {
    Ws.todos = []
    vi.stubGlobal('WebSocket', Ws)
    const respuestas = []
    vi.stubGlobal(
      'fetch',
      vi.fn((url) => {
        if (String(url).includes('/notificaciones/leer/')) return json({ marcadas: 1 })
        if (String(url).includes('/notificaciones/'))
          return new Promise((r) => respuestas.push((cuerpo) => r(json(cuerpo))))
        return Promise.reject(new TypeError('x'))
      }),
    )
    const sinLeer = { no_leidas: 1, results: [{ id: 9, tipo: 'solicitud.devuelta', leida_en: null }] }
    montar(B)
    await waitFor(() => expect(ctx.user?.id).toBe(B.id))
    respuestas.length = 0
    let carga
    act(() => {
      carga = ctx.cargarNotificaciones()
    })
    await waitFor(() => expect(respuestas.length).toBe(1))
    await act(async () => {
      respuestas[0](sinLeer)
      await carga
    })
    expect(ctx.notificaciones.no_leidas).toBe(1)
    // Una carga queda en camino (con la 9 sin leer) y la persona marca la 9 como leída
    let vieja
    act(() => {
      vieja = ctx.cargarNotificaciones()
    })
    await waitFor(() => expect(respuestas.length).toBe(2))
    let marcar
    act(() => {
      marcar = ctx.marcarLeidas([9])
    })
    expect(ctx.notificaciones.no_leidas).toBe(0) // en el acto
    await act(async () => {
      respuestas[1](sinLeer) // llega tarde la carga vieja
      await vieja
    })
    expect(ctx.notificaciones.no_leidas).toBe(0)
    await waitFor(() => expect(respuestas.length).toBe(3))
    await act(async () => {
      respuestas[2]({ no_leidas: 0, results: [{ id: 9, tipo: 'solicitud.devuelta', leida_en: 'x' }] })
      await marcar
    })
    expect(ctx.notificaciones.results[0].leida_en).toBe('x')
  })

  it('al salir y entrar otra cuenta no se ven las notificaciones de la anterior', async () => {
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    Ws.todos = []
    vi.stubGlobal('WebSocket', Ws)
    vi.stubGlobal(
      'fetch',
      vi.fn((url) =>
        String(url).includes('/notificaciones/')
          ? json({ no_leidas: 4, results: [] })
          : Promise.reject(new TypeError('x')),
      ),
    )
    montar(B)
    await waitFor(() => expect(Ws.todos.length).toBe(1))
    await abrir(Ws.todos[0])
    await waitFor(() => expect(ctx.notificaciones.no_leidas).toBe(4))
    localStorage.setItem('ilux_user', JSON.stringify(A))
    await act(async () => window.dispatchEvent(new StorageEvent('storage', { key: 'ilux_user' })))
    expect(ctx.notificaciones.no_leidas).toBe(0)
  })
})
