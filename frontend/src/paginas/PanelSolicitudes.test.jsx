import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const app = {
  avisar: vi.fn(),
  maestros: { proyectos: [{ id: 7, nombre: 'Obra norte' }], clientes: [{ id: 3, nombre: 'Cliente Demo' }] },
}
const archivados = { proyectos: [{ id: 70, nombre: 'Obra vieja' }], clientes: [{ id: 30, nombre: 'Cliente viejo' }] }
vi.mock('../componentes/useArchivados.js', () => ({ useArchivados: () => archivados })) // cómo se piden: en su prueba
vi.mock('../contexto.jsx', () => ({ useApp: () => app }))
const { api } = vi.hoisted(() => ({ api: { get: vi.fn() } }))
vi.mock('../api.js', async (orig) => ({ ...(await orig()), api }))
const { default: PanelSolicitudes } = await import('./PanelSolicitudes.jsx')

const fila = (n, extra = {}) => ({
  id: `u${n}`,
  numero_mostrado: `SOL-2030-000${n}`,
  creada_en: '2030-01-01T10:00:00Z',
  proyecto_nombre: 'Obra norte',
  cliente_nombre: 'Cliente Demo',
  solicitante_nombre: 'Oscar',
  numero_servicio: 1234567,
  estado: 'EN_REVISION',
  estado_nombre: 'En revisión',
  tipo_cotizacion: false,
  ...extra,
})
const montar = (dir = '/panel-solicitudes') =>
  render(
    <MemoryRouter initialEntries={[dir]}>
      <Routes>
        <Route path="/panel-solicitudes" element={<PanelSolicitudes />} />
        <Route path="/solicitudes/:id" element={<p>DETALLE</p>} />
      </Routes>
    </MemoryRouter>,
  )

describe('Panel de la líder (#33)', () => {
  beforeEach(() => vi.clearAllMocks())

  it('por defecto muestra lo por atender, con todos los datos del registro y la marca de cotización', async () => {
    api.get.mockResolvedValue({ results: [fila(1), fila(2, { tipo_cotizacion: true })], next: null })
    montar()
    const tabla = await screen.findByRole('region', { name: 'Solicitudes' })
    expect(api.get).toHaveBeenCalledWith(
      '/solicitudes/?estado=EN_REVISION%2CPENDIENTE_APROBACION_CLIENTE%2CPENDIENTE_AUTORIZACION',
    )
    const filas = within(tabla).getAllByRole('row')
    expect(filas[1]).toHaveTextContent('SOL-2030-0001')
    expect(filas[1]).toHaveTextContent('Obra norte')
    expect(filas[1]).toHaveTextContent('Cliente Demo')
    expect(filas[1]).toHaveTextContent('Oscar')
    expect(filas[1]).toHaveTextContent('1.234.567')
    expect(filas[1]).not.toHaveTextContent('Cotización')
    expect(filas[2]).toHaveTextContent('Cotización')
    expect(screen.queryByRole('option', { name: /Todas/ })).toBeNull() // la lista no lo muestra todo
  })

  it('filtra por estado y por cotización; buscar busca en todos los estados (#170)', async () => {
    api.get.mockResolvedValue({ results: [], next: null })
    montar()
    await screen.findByText(/No hay solicitudes en este estado/)
    await userEvent.selectOptions(screen.getByLabelText('Estado'), 'AUTORIZADA')
    await waitFor(() => expect(api.get).toHaveBeenLastCalledWith('/solicitudes/?estado=AUTORIZADA'))
    await userEvent.selectOptions(screen.getByLabelText('Cotización'), '1')
    await waitFor(() => expect(api.get).toHaveBeenLastCalledWith('/solicitudes/?cotizacion=1&estado=AUTORIZADA'))
    await userEvent.type(screen.getByLabelText('Buscar'), '0042')
    await waitFor(() => expect(api.get).toHaveBeenLastCalledWith('/solicitudes/?q=0042&cotizacion=1'))
    expect(screen.getByLabelText('Estado')).toBeDisabled()
  })

  it('AUD-105: abre con los filtros de la dirección; un estado que no existe vuelve a «Por atender»', async () => {
    api.get.mockResolvedValue({ results: [], next: null })
    const { unmount } = montar('/panel-solicitudes?estado=DEVUELTA&proyecto=7')
    await waitFor(() => expect(api.get).toHaveBeenLastCalledWith('/solicitudes/?proyecto=7&estado=DEVUELTA'))
    expect(screen.getByLabelText('Estado')).toHaveValue('DEVUELTA')
    unmount()
    montar('/panel-solicitudes?estado=NADA')
    expect(screen.getByLabelText('Estado')).toHaveValue('atender')
  })

  it('D32: abre con los filtros de una cifra del tablero, dice cuántas hay y deja quitarlos', async () => {
    api.get.mockResolvedValue({ results: [fila(1)], count: 7, next: null })
    montar('/panel-solicitudes?estado=todas&enviada_desde=2030-01-01&enviada_hasta=2030-01-31')
    await waitFor(() =>
      expect(api.get).toHaveBeenLastCalledWith('/solicitudes/?enviada_desde=2030-01-01&enviada_hasta=2030-01-31'),
    )
    expect(await screen.findByText('7 solicitudes')).toBeInTheDocument()
    expect(screen.getByLabelText('Estado')).toHaveDisplayValue('Todos los estados')
    await userEvent.click(
      screen.getByRole('button', { name: 'Quitar el filtro: Enviadas del 01/01/2030 al 31/01/2030' }),
    )
    // Sin ese filtro la lista no muestra todo: vuelve a lo por atender (#33)
    await waitFor(() => expect(screen.getByLabelText('Estado')).toHaveDisplayValue('Por atender'))
    expect(screen.queryByRole('option', { name: 'Todos los estados' })).toBeNull()
  })

  it('D32: las que se vencen salen por fecha requerida', async () => {
    api.get.mockResolvedValue({ results: [], next: null })
    montar('/panel-solicitudes?estado=todas&vence=1')
    await waitFor(() => expect(api.get).toHaveBeenLastCalledWith('/solicitudes/?vence=1&orden=requerida'))
    expect(screen.getByText('Se necesitan en 2 días o ya se pasó la fecha')).toBeInTheDocument()
  })

  it('#170: más filtros por proyecto, cliente y fechas, junto con el estado', async () => {
    api.get.mockResolvedValue({ results: [], next: null })
    montar()
    await screen.findByText(/No hay solicitudes en este estado/)
    await userEvent.click(screen.getByRole('button', { name: 'Más filtros' }))
    await userEvent.selectOptions(screen.getByLabelText('Proyecto'), '7')
    await userEvent.selectOptions(screen.getByLabelText('Cliente'), '3')
    await userEvent.type(screen.getByLabelText('Creada desde'), '2030-01-01')
    await userEvent.type(screen.getByLabelText('Hasta'), '2030-01-31')
    await waitFor(() =>
      expect(api.get).toHaveBeenLastCalledWith(
        '/solicitudes/?proyecto=7&cliente=3&desde=2030-01-01&hasta=2030-01-31' +
          '&estado=EN_REVISION%2CPENDIENTE_APROBACION_CLIENTE%2CPENDIENTE_AUTORIZACION',
      ),
    )
    expect(await screen.findByText('No hay solicitudes con esos filtros.')).toBeInTheDocument()
  })

  it('las nuevas llegan en vivo y se marcan; la fila abre el detalle', async () => {
    api.get.mockResolvedValueOnce({ results: [fila(1)], next: null })
    montar()
    await screen.findByText('SOL-2030-0001')
    api.get.mockResolvedValue({ results: [fila(2), fila(1)], next: null })
    window.dispatchEvent(new CustomEvent('ilux:aviso', { detail: { tipo: 'solicitud.enviada', id: 'u2' } }))
    expect(await screen.findByText('SOL-2030-0002')).toBeInTheDocument()
    expect(screen.getByText('Nueva')).toBeInTheDocument()
    await userEvent.click(within(screen.getAllByRole('row')[1]).getByText('Oscar'))
    expect(await screen.findByText('DETALLE')).toBeInTheDocument()
  })

  it('AUD-73: diez avisos seguidos piden la lista una vez, no diez', async () => {
    montar()
    await screen.findByText('SOL-2030-0001')
    const antes = api.get.mock.calls.length
    for (let i = 0; i < 10; i++)
      window.dispatchEvent(new CustomEvent('ilux:aviso', { detail: { tipo: 'solicitud.enviada', id: `u${i}` } }))
    await waitFor(() => expect(api.get.mock.calls.length).toBe(antes + 1))
  })

  it('AUD-18: si cambia el filtro antes de que llegue la respuesta anterior, se ve solo el filtro vigente', async () => {
    let soltar
    api.get.mockImplementation((ruta) => {
      if (ruta.includes('PENDIENTE_AUTORIZACION%2C') || ruta.endsWith('PENDIENTE_AUTORIZACION'))
        return new Promise((r) => (soltar = () => r({ results: [fila(1)], next: null })))
      return Promise.resolve({ results: [fila(8, { estado: 'CANCELADA', estado_nombre: 'Cancelada' })], next: null })
    })
    montar()
    await waitFor(() => expect(soltar).toBeDefined())
    await userEvent.selectOptions(screen.getByLabelText('Estado'), 'CANCELADA')
    expect(await screen.findByText('SOL-2030-0008')).toBeInTheDocument()
    soltar() // la de "Por atender" llega tarde
    await new Promise((r) => setTimeout(r, 30))
    expect(screen.queryByText('SOL-2030-0001')).toBeNull()
  })
})

it('AUD-138: los archivados salen aparte y sirven para filtrar', async () => {
  api.get.mockResolvedValue({ results: [], count: 0, next: null })
  render(<PanelSolicitudes />, { wrapper: MemoryRouter })
  for (const [campo, nombre] of [
    ['Proyecto', 'Obra vieja'],
    ['Cliente', 'Cliente viejo'],
  ]) {
    const opcion = within(screen.getByLabelText(campo)).getByRole('option', { name: nombre })
    expect(opcion.closest('optgroup')).toHaveAttribute('label', 'Archivados')
  }
  await userEvent.selectOptions(screen.getByLabelText('Proyecto'), 'Obra vieja')
  await waitFor(() => expect(api.get.mock.lastCall[0]).toMatch(/proyecto=70/))
})
