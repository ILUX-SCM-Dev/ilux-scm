import { render, screen, within } from '@testing-library/react'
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
    const motivo = screen.getByRole('region', { name: 'Qué te pidieron corregir' })
    expect(within(motivo).getByText('Falta el tablero')).toBeInTheDocument()
    expect(motivo).toHaveTextContent(/Laura la devolvió el .*2030/)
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

describe('El motivo de la devolución (AUD-122)', () => {
  beforeEach(async () => {
    await borrarTodo()
    vi.clearAllMocks()
    app.user = { id: 5 }
  })
  const caja = (name = 'Qué te pidieron corregir') => screen.findByRole('region', { name })
  const antes = (a, b) => Boolean(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING)

  it('va entre «Te toca a ti» y «Acciones», y no se repite fuera del Historial', async () => {
    api.get.mockResolvedValue(sol())
    montar()
    const motivo = await caja()
    expect(antes(screen.getByText('Te toca a ti:'), motivo)).toBe(true)
    expect(antes(motivo, screen.getByRole('heading', { name: 'Acciones' }))).toBe(true)
    const veces = screen.getAllByText(/Falta el tablero/)
    expect(veces).toHaveLength(2)
    expect(motivo).toContainElement(veces[0])
    expect(veces[1].closest('.historial')).not.toBeNull()
  })

  it('si la devolvieron varias veces, dice lo último que pidieron y conserva los renglones', async () => {
    const otra = {
      por_nombre: 'Marta',
      comentario: 'Cambia la fecha\ny quita el taladro',
      fecha: '2030-01-05T15:00:00Z',
    }
    api.get.mockResolvedValue(sol({ devoluciones: [...sol().devoluciones, otra] }))
    montar()
    const motivo = await caja()
    expect(motivo.querySelector('.motivo-texto').textContent).toBe(otra.comentario)
    expect(motivo).toHaveTextContent('Marta la devolvió')
    expect(motivo).not.toHaveTextContent('Falta el tablero')
  })

  it('la líder y los demás lo ven con otro título', async () => {
    app.user = { id: 9 }
    api.get.mockResolvedValue(sol({ acciones: [] }))
    montar()
    expect(await caja('Qué se pidió corregir')).toHaveTextContent('Falta el tablero')
    expect(screen.queryByText('Qué te pidieron corregir')).toBeNull()
  })

  it('sin señal sale de la copia del celular', async () => {
    await guardarDato('solicitud_5_u1', sol())
    api.get.mockRejectedValue(new ApiError('Sin conexión', 0))
    montar()
    expect(await caja()).toHaveTextContent('Falta el tablero')
  })

  it('desaparece al volver a enviarla y no sale en otros estados', async () => {
    api.get.mockResolvedValueOnce(sol())
    montar()
    await caja()
    for (const estado of ['EN_REVISION', 'EN_ELABORACION', 'PENDIENTE_AUTORIZACION', 'AUTORIZADA', 'CANCELADA']) {
      api.get.mockResolvedValueOnce(sol({ estado, estado_nombre: `Ahora ${estado}` }))
      window.dispatchEvent(new CustomEvent('ilux:aviso', { detail: { tipo: 'solicitud.cambio', id: 'u1' } }))
      await screen.findByText(`Ahora ${estado}`)
      expect(screen.queryByRole('region', { name: /corregir/ })).toBeNull()
      expect(screen.getByText(/Falta el tablero/).closest('.historial')).not.toBeNull()
    }
  })
})
