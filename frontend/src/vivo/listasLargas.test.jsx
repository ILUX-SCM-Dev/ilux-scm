import 'fake-indexeddb/auto'
import { act, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

// AUD-139: después de «Cargar más», un aviso en vivo refresca lo que ya estaba a la vista sin encoger la lista
const app = {
  user: { id: 5, perfil: 'LIDER' },
  online: true,
  cola: [],
  version: 0,
  avisar: vi.fn(),
  cargarMaestros: vi.fn(),
  marcarLeidas: vi.fn(),
  puede: (a) => a === 'catalogo.gestionar',
  maestros: { proyectos: [], clientes: [], unidades: [], catalogo: [] },
}
vi.mock('../contexto.jsx', () => ({ useApp: () => app }))
vi.mock('../componentes/useArchivados.js', () => ({ useArchivados: () => ({ proyectos: [], clientes: [] }) }))
const { api } = vi.hoisted(() => ({ api: { get: vi.fn() } }))
vi.mock('../api.js', async (orig) => ({ ...(await orig()), api }))
const pantalla = async (nombre) => (await import(`../paginas/${nombre}.jsx`)).default

const solicitud = (n) => ({
  id: `s${n}`,
  numero_mostrado: `FILA-${n}`,
  estado: 'AUTORIZADA',
  estado_nombre: 'Autorizada',
  creada_en: '2030-01-01T10:00:00Z',
  enviada_en: '2030-01-01T10:00:00Z',
  fecha_requerida: '2030-01-10',
  firmas: [],
})
const LISTAS = [
  ['Historial', '/despachos/?', 'remision.despachada', (n) => ({ id: `r${n}`, numero_texto: `FILA-${n}` })],
  ['PanelSolicitudes', '/solicitudes/?', 'solicitud.enviada', solicitud],
  ['BandejaAlmacen', '/solicitudes/?', 'solicitud.autorizada', solicitud],
  ['MisSolicitudes', '/solicitudes/?', 'solicitud.autorizada', solicitud],
  ['Avisos', '/notificaciones/bandeja/', 'solicitud.enviada', (n) => ({ id: n, texto: `FILA-${n}` })],
  [
    'Gestion',
    '/materiales/?',
    'catalogo.cambio',
    (n) => ({ id: n, codigo: `C${n}`, nombre: `FILA-${n}`, activo: true }),
  ],
]
const TOTAL = 63
let total, falla
// Un servidor de mentira que reparte de a 50, como el de verdad; la fila nueva entra de primera
function servir(ruta, fila) {
  api.get.mockImplementation(async (url) => {
    if (!url.startsWith(ruta)) return url.startsWith('/reportes') ? { receptores: [] } : { count: 0, results: [] }
    if (falla) throw new Error('No hay conexión.')
    const u = new URL('http://x/api' + url)
    const pagina = Number(u.searchParams.get('page') || 1)
    const todas = Array.from({ length: total }, (_, i) => fila(total - i))
    u.searchParams.set('page', pagina + 1)
    const results = todas.slice((pagina - 1) * 50, pagina * 50)
    return { results, count: total, no_leidas: total, next: pagina * 50 < total ? u.href : null }
  })
}
const filas = () => new Set(document.body.textContent.match(/FILA-\d+/g)).size
const avisar = (tipo) =>
  act(async () => window.dispatchEvent(new CustomEvent('ilux:aviso', { detail: { tipo, id: 'x' } })))
const botonMas = () => screen.findByRole('button', { name: /Cargar más|Ver más/ })

beforeEach(() => {
  vi.clearAllMocks()
  total = TOTAL
  falla = false
})

describe.each(LISTAS)('%s', (nombre, ruta, tipo, fila) => {
  async function conTodo() {
    servir(ruta, fila)
    const Pantalla = await pantalla(nombre)
    render(<Pantalla />, { wrapper: MemoryRouter })
    await userEvent.click(await botonMas())
    await waitFor(() => expect(filas()).toBe(TOTAL))
  }

  it('sigue con todo lo que estaba a la vista, trae la nueva y solo esa se marca', async () => {
    await conTodo()
    const vistas = []
    const ojo = new MutationObserver(() => vistas.push(filas()))
    ojo.observe(document.body, { childList: true, subtree: true })
    total = TOTAL + 1
    await avisar(tipo)
    await waitFor(() => expect(filas()).toBe(TOTAL + 1))
    ojo.disconnect()
    expect(Math.min(...vistas)).toBeGreaterThanOrEqual(TOTAL) // en ningún momento se encogió
    expect(screen.queryAllByText('Nueva').length).toBeLessThanOrEqual(1)
  })

  it('si no se tocó «Cargar más», un aviso pide solo la primera página', async () => {
    servir(ruta, fila)
    const Pantalla = await pantalla(nombre)
    render(<Pantalla />, { wrapper: MemoryRouter })
    await botonMas()
    const pedidas = () => api.get.mock.calls.filter(([u]) => u.startsWith(ruta)).length
    const antes = pedidas()
    await avisar(tipo)
    await waitFor(() => expect(pedidas()).toBe(antes + 1))
    expect(filas()).toBe(50)
  })
})

it.each([LISTAS[0], LISTAS[5]])(
  '%s: si «Cargar más» falla lo dice y conserva la lista',
  async (nombre, ruta, _, fila) => {
    servir(ruta, fila)
    const Pantalla = await pantalla(nombre)
    render(<Pantalla />, { wrapper: MemoryRouter })
    const boton = await botonMas()
    falla = true
    await userEvent.click(boton)
    await waitFor(() => expect(app.avisar).toHaveBeenCalledWith('No se pudieron traer más. No hay conexión.', 'error'))
    expect(filas()).toBe(50)
  },
)

it('el Historial se entera cuando almacén genera o despacha: a quien solo consulta le llega `solicitud.cambio`', async () => {
  servir(LISTAS[0][1], LISTAS[0][3])
  const Historial = await pantalla('Historial')
  render(<Historial />, { wrapper: MemoryRouter })
  await screen.findByText('FILA-63')
  total = TOTAL + 1
  await avisar('solicitud.cambio')
  expect(await screen.findByText('FILA-64')).toBeInTheDocument()
})
