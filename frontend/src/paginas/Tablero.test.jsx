import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, useLocation } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const app = {
  maestros: { proyectos: [{ id: 7, nombre: 'Obra norte' }], clientes: [{ id: 3, nombre: 'Cliente Demo' }] },
}
const archivados = { proyectos: [{ id: 70, nombre: 'Obra vieja' }], clientes: [{ id: 30, nombre: 'Cliente viejo' }] }
vi.mock('../componentes/useArchivados.js', () => ({ useArchivados: () => archivados })) // cómo se piden: en su prueba
vi.mock('../contexto.jsx', () => ({ useApp: () => app }))
const { api } = vi.hoisted(() => ({ api: { get: vi.fn() } }))
vi.mock('../api.js', async (orig) => ({ ...(await orig()), api }))
const { default: Tablero } = await import('./Tablero.jsx')

const sol = (valor, filtro) => ({ valor, lista: 'solicitudes', filtro })
const rem = (valor, filtro) => ({ valor, lista: 'remisiones', filtro })
const cada = (estado, estado_nombre, x) => ({ estado, estado_nombre, ...x })
const datos = (extra = {}) => ({
  hoy: '2030-01-20',
  atencion: {
    firma: sol(2, { estado: 'PENDIENTE_AUTORIZACION' }),
    vence: { dias: 2, ...sol(1, { por_vencer: 'true' }) },
  },
  solicitudes: [
    cada('EN_REVISION', 'En revisión', sol(4, { estado: 'EN_REVISION' })),
    cada('PENDIENTE_AUTORIZACION', 'Pendiente de autorización', sol(2, { estado: 'PENDIENTE_AUTORIZACION' })),
  ],
  remisiones: [cada('DESPACHADA', 'Despachada', rem(5, { estado: 'DESPACHADA' }))],
  atascos: {
    dias: 3,
    total: 9,
    filas: [
      {
        tipo: 'solicitud',
        id: 's1',
        numero: 'SOL-1',
        proyecto: 'Obra norte',
        estado: 'EN_REVISION',
        estado_nombre: 'En revisión',
        dias: 12,
      },
      {
        tipo: 'remision',
        id: 'r1',
        numero: '0007',
        proyecto: 'Obra sur',
        estado: 'DESPACHADA',
        estado_nombre: 'Despachada',
        dias: 4,
      },
    ],
  },
  novedades: [
    {
      remision: 'r2',
      numero: '0008',
      proyecto: 'Obra norte',
      recibio: 'Oscar',
      fecha: '2030-01-19T15:00:00Z',
      elementos: [{ nombre: 'Tubo EMT', enviado: '4.000', recibido: '1.500', novedad: 'Llegaron menos' }],
    },
  ],
  periodo: {
    desde: '2030-01-01',
    hasta: '2030-01-20',
    enviadas: sol(11, { enviada_desde: '2030-01-01', enviada_hasta: '2030-01-20' }),
    remisionadas: sol(6, {}),
    canceladas: sol(1, {}),
    generadas: rem(8, {}),
    recibidas: rem(7, {}),
    con_novedades: rem(3, {}),
    anuladas: rem(0, {}),
    tiempos: {
      enviada_a_autorizada: { segundos: 187200, calculado_con: 5 },
      despachada_a_recibida: { segundos: null, calculado_con: 0 },
    },
    semanas: [
      { desde: '2030-01-01', hasta: '2030-01-06', enviadas: 9, recibidas: 3 },
      { desde: '2030-01-07', hasta: '2030-01-13', enviadas: 2, recibidas: 4 },
    ],
  },
  ...extra,
})
const Direccion = () => <output data-testid="dir">{useLocation().search}</output>
const montar = (dir = '/tablero') =>
  render(
    <MemoryRouter initialEntries={[dir]}>
      <Tablero />
      <Direccion />
    </MemoryRouter>,
  )
const destino = (nombre) => screen.getByRole('link', { name: nombre }).getAttribute('href')

describe('Tablero de la directora (D32)', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    api.get.mockResolvedValue(datos())
  })
  afterEach(() => vi.useRealTimers())

  it('cada cifra abre su lista con el filtro que manda la API', async () => {
    montar()
    expect(await screen.findByRole('link', { name: '2 Solicitudes esperan tu firma' })).toBeInTheDocument()
    expect(api.get).toHaveBeenCalledWith('/tablero/?periodo=mes')
    expect(destino('2 Solicitudes esperan tu firma')).toBe('/panel-solicitudes?estado=PENDIENTE_AUTORIZACION')
    // Sin estado son todas: si no, la lista abriría en «Por atender» y no coincidiría con la cifra
    expect(destino(/^1 Se necesita en los próximos 2 días/)).toBe('/panel-solicitudes?estado=todas&por_vencer=true')
    expect(destino('4 En revisión')).toBe('/panel-solicitudes?estado=EN_REVISION')
    expect(destino('5 En camino')).toBe('/remisiones?estado=DESPACHADA')
    expect(destino('11 Enviadas')).toBe(
      '/panel-solicitudes?estado=todas&enviada_desde=2030-01-01&enviada_hasta=2030-01-20',
    )
  })

  it('dice qué está atascado, desde cuándo y cuántos más hay', async () => {
    montar()
    const tabla = await screen.findByRole('region', { name: 'Lo que lleva más tiempo quieto' })
    expect(within(tabla).getByRole('link', { name: 'SOL-1' })).toHaveAttribute('href', '/solicitudes/s1')
    expect(within(tabla).getByRole('link', { name: 'Remisión 0007' })).toHaveAttribute('href', '/despachos/r1')
    expect(within(tabla).getByText('12 días')).toBeInTheDocument()
    expect(screen.getByText(/desde hace 3 días o más\. Son 9; aquí van las 2 más antiguas/)).toBeInTheDocument()
  })

  it('muestra las novedades, el tiempo típico y la gráfica también en palabras', async () => {
    montar()
    expect(await screen.findByRole('link', { name: 'Remisión 0008' })).toHaveAttribute('href', '/despachos/r2')
    expect(screen.getByText(/Llegaron menos \(llegó 1,5 de 4\)/)).toBeInTheDocument()
    expect(screen.getByText('2 días y 4 h')).toBeInTheDocument()
    expect(screen.getByText('con 5 solicitudes')).toBeInTheDocument()
    expect(screen.getByText('Todavía no hay remisiones para calcularlo')).toBeInTheDocument()
    expect(screen.getByText('01/01 a 06/01: solicitudes enviadas, 9; remisiones recibidas, 3')).toBeInTheDocument()
  })

  it('sin nada pendiente lo dice con palabras', async () => {
    const d = datos({ novedades: [], atascos: { dias: 3, total: 0, filas: [] } })
    d.atencion.firma.valor = 0
    d.atencion.vence.valor = 0
    api.get.mockResolvedValue(d)
    montar()
    expect(await screen.findByText('No hay nada esperando tu firma')).toBeInTheDocument()
    expect(screen.getByText('Nada pendiente para los próximos 2 días')).toBeInTheDocument()
    expect(screen.getByText('Nada está atascado.')).toBeInTheDocument()
    expect(screen.getByText('Ninguna recepción ha tenido novedades.')).toBeInTheDocument()
  })

  it('el proyecto y las fechas quedan en la dirección; con fechas no pide hasta tener las dos', async () => {
    montar('/tablero?proyecto=7')
    await screen.findByText('Lo que necesita atención')
    expect(api.get).toHaveBeenLastCalledWith('/tablero/?periodo=mes&proyecto=7')
    await userEvent.click(screen.getByRole('button', { name: 'Entre fechas' }))
    expect(screen.getByText('Elige las dos fechas.')).toBeInTheDocument()
    expect(api.get).toHaveBeenCalledTimes(1)
    await userEvent.type(screen.getByLabelText('Desde'), '2030-01-05')
    expect(api.get).toHaveBeenCalledTimes(1)
    await userEvent.type(screen.getByLabelText('Hasta'), '2030-01-09')
    await waitFor(() =>
      expect(api.get).toHaveBeenLastCalledWith('/tablero/?periodo=fechas&proyecto=7&desde=2030-01-05&hasta=2030-01-09'),
    )
    expect(screen.getByTestId('dir')).toHaveTextContent('proyecto=7')
    await userEvent.click(screen.getByRole('button', { name: 'Esta semana' }))
    await waitFor(() => expect(api.get).toHaveBeenLastCalledWith('/tablero/?periodo=semana&proyecto=7'))
    expect(screen.getByRole('button', { name: 'Esta semana' })).toHaveAttribute('aria-pressed', 'true')
  })

  it('se actualiza con los avisos en vivo, una sola vez si llegan varios', async () => {
    montar()
    await screen.findByText('Solicitudes esperan tu firma')
    vi.useFakeTimers()
    const d = datos()
    d.atencion.firma.valor = 3
    api.get.mockResolvedValue(d)
    for (const tipo of ['solicitud.cambio', 'solicitud.pendiente_autorizacion', 'remision.recibida'])
      window.dispatchEvent(new CustomEvent('ilux:aviso', { detail: { tipo, id: 'x' } }))
    await act(() => vi.advanceTimersByTimeAsync(5000))
    expect(screen.getByRole('link', { name: '3 Solicitudes esperan tu firma' })).toBeInTheDocument()
    expect(api.get.mock.calls.length).toBeLessThanOrEqual(3) // la primera y, como mucho, dos por la ráfaga
  })

  it('si falla lo dice, sin tarjetas en blanco', async () => {
    api.get.mockRejectedValue(new Error('No hay conexión con el servidor'))
    montar()
    expect(await screen.findByRole('alert')).toHaveTextContent('No hay conexión con el servidor')
    expect(screen.queryByText('Lo que necesita atención')).toBeNull()
  })
})

it('AUD-138: los archivados salen aparte y sirven para filtrar', async () => {
  api.get.mockResolvedValue(datos())
  render(<Tablero />, { wrapper: MemoryRouter })
  for (const [campo, nombre] of [
    ['Proyecto', 'Obra vieja'],
    ['Cliente', 'Cliente viejo'],
  ]) {
    const opcion = within(screen.getByLabelText(campo)).getByRole('option', { name: nombre })
    expect(opcion.closest('optgroup')).toHaveAttribute('label', 'Archivados')
  }
  await userEvent.selectOptions(screen.getByLabelText('Proyecto'), 'Obra vieja')
  await waitFor(() => expect(api.get).toHaveBeenLastCalledWith('/tablero/?periodo=mes&proyecto=70'))
})
