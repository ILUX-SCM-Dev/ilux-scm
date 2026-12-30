import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { hoy } from '../formato.js'

const app = {
  avisar: vi.fn(),
  maestros: { proyectos: [{ id: 7, nombre: 'Obra norte' }], clientes: [{ id: 3, nombre: 'Cliente Demo' }] },
}
vi.mock('../contexto.jsx', () => ({ useApp: () => app }))
const { api } = vi.hoisted(() => ({ api: { get: vi.fn() } }))
vi.mock('../componentes/EsperaPorTi.jsx', () => ({ default: () => <p>LO QUE ESPERA</p> })) // tiene sus pruebas
vi.mock('../api.js', async (orig) => ({ ...(await orig()), api }))
const { default: BandejaAlmacen } = await import('./BandejaAlmacen.jsx')

const fila = (n, extra = {}) => ({
  id: `u${n}`,
  numero_mostrado: `SOL-2030-000${n}`,
  enviada_en: '2030-01-01T10:00:00Z',
  fecha_requerida: '2030-01-10',
  proyecto_nombre: 'Obra norte',
  cliente_nombre: 'Cliente Demo',
  solicitante_nombre: 'Oscar',
  estado: 'AUTORIZADA',
  estado_nombre: 'Autorizada para almacén',
  total_elementos: 3,
  firmas: [{ usuario_nombre: 'Laura Gómez', tipo: 'LIDER', fecha: '2030-01-02T15:00:00Z' }],
  ...extra,
})
const montar = () =>
  render(
    <MemoryRouter initialEntries={['/bandeja']}>
      <Routes>
        <Route path="/bandeja" element={<BandejaAlmacen />} />
        <Route path="/solicitudes/:id" element={<p>DETALLE</p>} />
      </Routes>
    </MemoryRouter>,
  )
const aviso = (tipo) => window.dispatchEvent(new CustomEvent('ilux:aviso', { detail: { tipo, id: 'u9' } }))

describe('Bandeja de almacén (#39)', () => {
  beforeEach(() => vi.clearAllMocks())

  it('pide solo autorizadas y en despacho, ordenadas por fecha requerida, con los datos de cada una', async () => {
    api.get.mockResolvedValue({ results: [fila(1)], next: null })
    montar()
    const tabla = await screen.findByRole('region', { name: 'Bandeja de almacén' })
    expect(api.get).toHaveBeenCalledWith('/solicitudes/?estado=AUTORIZADA%2CEN_PROCESO_DESPACHO&orden=requerida')
    const f = within(tabla).getAllByRole('row')[1]
    for (const texto of ['SOL-2030-0001', 'Obra norte', 'Cliente Demo', 'Oscar', 'Laura Gómez', 'Líder', 'Autorizada'])
      expect(f).toHaveTextContent(texto)
    expect(within(f).getByText('3')).toBeInTheDocument()
  })

  it('AUD-134: arriba dice lo que espera por almacén, también si no hay solicitudes', async () => {
    api.get.mockResolvedValue({ results: [], next: null })
    montar()
    const vacia = await screen.findByText('No hay solicitudes por despachar.')
    expect(screen.getByText('LO QUE ESPERA').compareDocumentPosition(vacia)).toBe(Node.DOCUMENT_POSITION_FOLLOWING)
  })

  it('marca las vencidas y las de hoy', async () => {
    api.get.mockResolvedValue({
      results: [fila(1, { fecha_requerida: '2020-01-01' }), fila(2, { fecha_requerida: hoy() }), fila(3)],
      next: null,
    })
    montar()
    const filas = within(await screen.findByRole('region', { name: 'Bandeja de almacén' })).getAllByRole('row')
    expect(filas[1]).toHaveTextContent('Vencida')
    expect(filas[2]).toHaveTextContent('Para hoy')
    expect(filas[3]).not.toHaveTextContent(/Vencida|Para hoy/)
  })

  it('filtra por estado, busca y filtra por proyecto dentro de la bandeja (#170)', async () => {
    api.get.mockResolvedValue({ results: [], next: null })
    montar()
    await screen.findByText('No hay solicitudes por despachar.')
    await userEvent.selectOptions(screen.getByLabelText('Mostrar'), 'EN_PROCESO_DESPACHO')
    await waitFor(() =>
      expect(api.get).toHaveBeenLastCalledWith('/solicitudes/?estado=EN_PROCESO_DESPACHO&orden=requerida'),
    )
    await userEvent.type(screen.getByLabelText('Buscar'), 'obra')
    await userEvent.selectOptions(screen.getByLabelText('Proyecto'), '7')
    await waitFor(() =>
      expect(api.get).toHaveBeenLastCalledWith(
        '/solicitudes/?estado=EN_PROCESO_DESPACHO&orden=requerida&q=obra&proyecto=7',
      ),
    )
    expect(await screen.findByText('No hay solicitudes por despachar con esos filtros.')).toBeInTheDocument()
    expect(screen.queryByLabelText('Cliente')).toBeNull() // la bandeja solo filtra por proyecto
  })

  it('una autorizada nueva llega sola y se marca como nueva', async () => {
    api.get.mockResolvedValueOnce({ results: [fila(1)], next: null })
    montar()
    await screen.findByText('SOL-2030-0001')
    api.get.mockResolvedValueOnce({ results: [fila(9), fila(1)], next: null })
    aviso('solicitud.autorizada')
    const nueva = (await screen.findByText('SOL-2030-0009')).closest('tr')
    expect(nueva).toHaveTextContent('Nueva')
    expect(screen.getByText('SOL-2030-0001').closest('tr')).not.toHaveTextContent('Nueva')
  })

  it('al tocar una fila abre el detalle', async () => {
    api.get.mockResolvedValue({ results: [fila(1)], next: null })
    montar()
    const tabla = await screen.findByRole('region', { name: 'Bandeja de almacén' })
    await userEvent.click(within(tabla).getByText('Obra norte')) // el filtro de proyecto también dice «Obra norte»
    expect(await screen.findByText('DETALLE')).toBeInTheDocument()
  })
})
