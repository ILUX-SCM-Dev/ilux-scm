import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api.js'
import { borrarTodo, guardarDato } from '../sinconexion/almacen.js'
import { leerEnCurso } from '../solicitudes/formulario.js'

const app = { user: { id: 5 }, online: true, maestros: { catalogo: [] }, avisar: vi.fn(), puede: () => false }
vi.mock('../contexto.jsx', () => ({ useApp: () => app }))
const { api } = vi.hoisted(() => ({ api: { get: vi.fn() } }))
vi.mock('../api.js', async (orig) => ({ ...(await orig()), api }))
const { default: DetalleSolicitud } = await import('./DetalleSolicitud.jsx')

const sol = (extra = {}) => ({
  id: 'u1',
  numero: 'SOL-2030-0001',
  numero_mostrado: 'SOL-2030-0001',
  estado: 'DEVUELTA',
  estado_nombre: 'Devuelta para corrección',
  solicitante: 5,
  solicitante_nombre: 'Oscar',
  proyecto: 7,
  proyecto_nombre: 'Obra norte',
  cliente_nombre: 'Cliente Demo',
  creada_en: '2030-01-01T10:00:00Z',
  fecha_requerida: '2030-01-10',
  numero_servicio: 1234567,
  tipo_material: true,
  tipo_cotizacion: true,
  elementos: [{ id: 1, material: 1, codigo: '100', nombre: 'Cable', unidad: 'MT', cantidad: '12.50' }],
  actividades: ['Tender cable'],
  observaciones: 'Línea 1\nLínea 2',
  devoluciones: [{ por_nombre: 'Laura', comentario: 'Falta el tablero', fecha: '2030-01-02T15:00:00Z' }],
  autorizaciones: [],
  aprobacion_cliente: null,
  acciones: ['editar', 'enviar', 'cancelar'],
  version: 4,
  ...extra,
})
const montar = () =>
  render(
    <MemoryRouter initialEntries={['/solicitudes/u1']}>
      <Routes>
        <Route path="/solicitudes/:id" element={<DetalleSolicitud />} />
        <Route path="/solicitudes/nueva" element={<p>FORMULARIO</p>} />
      </Routes>
    </MemoryRouter>,
  )

describe('Detalle de solicitud (#32)', () => {
  beforeEach(async () => {
    await borrarTodo()
    vi.clearAllMocks()
  })

  it('muestra todo, el motivo de la devolución y lleva a corregir con la versión del servidor', async () => {
    api.get.mockResolvedValue(sol())
    montar()
    expect(await screen.findByRole('heading', { name: 'Solicitud SOL-2030-0001' })).toBeInTheDocument()
    expect(screen.getByText(/Laura la devolvió .*Falta el tablero/)).toBeInTheDocument()
    expect(screen.getByText('Cotización')).toBeInTheDocument()
    expect(screen.getByText('1.234.567')).toHaveClass('campo-destacado')
    expect(screen.getByText('12,5')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Corregir y reenviar' }))
    expect(await screen.findByText('FORMULARIO')).toBeInTheDocument()
    expect(await leerEnCurso(5)).toMatchObject({ id: 'u1', version: 4, estado: 'DEVUELTA' })
  })

  it('sin señal usa la copia guardada en el celular', async () => {
    await guardarDato('solicitud_5_u1', sol())
    api.get.mockRejectedValue(new ApiError('Sin conexión', 0))
    montar()
    expect(await screen.findByText(/última copia guardada/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Corregir y reenviar' })).toBeInTheDocument()
  })

  it('sin señal y sin copia lo dice', async () => {
    api.get.mockRejectedValue(new ApiError('Sin conexión', 0))
    montar()
    expect(await screen.findByRole('alert')).toHaveTextContent('sin una copia')
  })

  it('quien no la puede editar (otra persona o ya enviada) no ve el botón', async () => {
    api.get.mockResolvedValue(sol({ estado: 'EN_REVISION', estado_nombre: 'En revisión', acciones: [] }))
    montar()
    await screen.findByRole('heading', { name: /SOL-2030-0001/ })
    expect(screen.queryByRole('button', { name: /Corregir|Continuar/ })).toBeNull()
  })

  it('se actualiza sola si llega un aviso de esa solicitud', async () => {
    api.get.mockResolvedValueOnce(sol()).mockResolvedValue(sol({ estado: 'EN_REVISION', estado_nombre: 'En revisión' }))
    montar()
    await screen.findByText('Devuelta para corrección')
    window.dispatchEvent(new CustomEvent('ilux:aviso', { detail: { tipo: 'solicitud.cambio', id: 'u1' } }))
    expect(await screen.findByText('En revisión')).toBeInTheDocument()
  })
})
