import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api.js'

// La cámara no existe en jsdom: el escáner de prueba "lee" un código con un botón
vi.mock('../componentes/Scanner.jsx', () => ({
  default: ({ onCodigo }) => (
    <button type="button" onClick={() => onCodigo('300')}>
      leer 300
    </button>
  ),
}))

const catalogo = [
  { id: 1, codigo: '100', nombre: 'Cable', unidad: 'MT', admite_decimales: true, tipo: 'MATERIAL' },
  { id: 2, codigo: '200', nombre: 'Tubo', unidad: 'UND', admite_decimales: false, tipo: 'MATERIAL' },
  { id: 3, codigo: '300', nombre: 'Cinta', unidad: 'UND', admite_decimales: false, tipo: 'MATERIAL' },
]
const app = { maestros: { catalogo }, avisar: vi.fn(), online: true, puede: () => true }
vi.mock('../contexto.jsx', () => ({ useApp: () => app }))
const { api } = vi.hoisted(() => ({ api: { get: vi.fn(), patch: vi.fn(), post: vi.fn() } }))
vi.mock('../api.js', async (orig) => ({ ...(await orig()), api }))
const { default: PrepararDespacho } = await import('./PrepararDespacho.jsx')

const prep = (extra = {}) => ({
  id: 'r1',
  numero: null,
  estado: 'EN_PREPARACION',
  estado_nombre: 'En preparación',
  creada_por_nombre: 'Andrés',
  creada_en: '2030-01-03T10:00:00Z',
  version: 2,
  acciones: ['editar', 'descartar', 'generar'],
  solicitud_datos: {
    id: 's1',
    numero: 'SOL-2030-0007',
    proyecto_nombre: 'Obra norte',
    cliente_nombre: 'Cliente Demo',
    solicitante_nombre: 'Oscar',
    fecha_requerida: '2030-01-10',
    observaciones: '',
  },
  pedido: [
    { material: 1, codigo: '100', nombre: 'Cable', unidad: 'MT', pedido: '12.50', pendiente: '12.50' },
    { material: 2, codigo: '200', nombre: 'Tubo', unidad: 'UND', pedido: '4.00', pendiente: '4.00' },
  ],
  elementos: [
    {
      material: 1,
      codigo: '100',
      nombre: 'Cable',
      unidad: 'MT',
      admite_decimales: true,
      cantidad: '12.50',
      observacion: '',
    },
    {
      material: 2,
      codigo: '200',
      nombre: 'Tubo',
      unidad: 'UND',
      admite_decimales: false,
      cantidad: '4.00',
      observacion: '',
    },
  ],
  ...extra,
})
const montar = () =>
  render(
    <MemoryRouter initialEntries={['/despachos/r1']}>
      <Routes>
        <Route path="/despachos/:id" element={<PrepararDespacho />} />
        <Route path="/solicitudes/:id" element={<p>SOLICITUD</p>} />
      </Routes>
    </MemoryRouter>,
  )
const aviso = (id = 'r1') =>
  window.dispatchEvent(new CustomEvent('ilux:aviso', { detail: { tipo: 'remision.cambio', id } }))

describe('Preparar el despacho (#40)', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    app.online = true
  })

  it('muestra lo pedido al lado de la copia de trabajo', async () => {
    api.get.mockResolvedValue(prep())
    montar()
    expect(await screen.findByRole('heading', { name: 'Preparar despacho · SOL-2030-0007' })).toBeInTheDocument()
    const pedido = screen.getByRole('region', { name: 'Lo pedido en la solicitud' })
    expect(within(pedido).getAllByRole('row')).toHaveLength(3)
    const envio = screen.getByRole('region', { name: 'Elementos del despacho' })
    expect(within(envio).getByText('Cable')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Guardado' })).toBeDisabled() // sin cambios no hay nada que guardar
  })

  it('quita uno, agrega otro con el escáner y guarda con la versión que se cargó', async () => {
    api.get.mockResolvedValue(prep())
    api.patch.mockResolvedValue(prep({ version: 3 }))
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Eliminar 200' }))
    await userEvent.click(screen.getByRole('button', { name: 'Escanear código' }))
    await userEvent.click(screen.getByRole('button', { name: 'leer 300' }))
    await userEvent.type(screen.getByLabelText('Cantidad'), '3')
    await userEvent.click(screen.getByRole('button', { name: /Agregar/ }))
    await userEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    await waitFor(() => expect(api.patch).toHaveBeenCalled())
    expect(api.patch).toHaveBeenCalledWith('/despachos/r1/', {
      version: 2,
      elementos: [
        { material: 1, cantidad: '12.5', observacion: '' },
        { material: 3, cantidad: '3', observacion: '' },
      ],
    })
  })

  it('si otra persona guardó antes (409) avisa y no pisa su trabajo', async () => {
    api.get.mockResolvedValue(prep())
    api.patch.mockRejectedValue(new ApiError('Versión vieja', 409, 'version'))
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Eliminar 200' }))
    await userEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    expect(await screen.findByText(/Otra persona de almacén cambió esta preparación/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Guardar cambios' })).toBeDisabled()
    expect(api.patch).toHaveBeenCalledTimes(1)
    api.get.mockResolvedValue(prep({ version: 5 }))
    await userEvent.click(screen.getByRole('button', { name: /Ver la versión actual/ }))
    expect(await screen.findByRole('button', { name: 'Eliminar 200' })).toBeInTheDocument()
    expect(screen.queryByText(/Otra persona de almacén/)).toBeNull()
  })

  it('un cambio en vivo recarga si no hay cambios propios; si los hay, avisa', async () => {
    api.get.mockResolvedValue(prep())
    montar()
    await screen.findByRole('button', { name: 'Eliminar 200' })
    api.get.mockResolvedValue(prep({ version: 3, elementos: prep().elementos.slice(0, 1) }))
    aviso()
    await waitFor(() => expect(screen.queryByRole('button', { name: 'Eliminar 200' })).toBeNull())
    await userEvent.click(screen.getByRole('button', { name: 'Eliminar 100' }))
    aviso()
    expect(await screen.findByText(/Otra persona de almacén cambió/)).toBeInTheDocument()
    aviso('otra') // de otra preparación: no importa
  })

  it('descartar pide confirmación y vuelve a la solicitud', async () => {
    api.get.mockResolvedValue(prep())
    api.post.mockResolvedValue({ solicitud: 's1', solicitud_estado: 'AUTORIZADA' })
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Descartar preparación' }))
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Descartar' }))
    expect(api.post).toHaveBeenCalledWith('/despachos/r1/descartar/', { version: 2 })
    expect(await screen.findByText('SOLICITUD')).toBeInTheDocument()
  })

  it('generada: muestra el número, lo enviado y lo que queda pendiente, sin botones', async () => {
    api.get.mockResolvedValue(
      prep({
        estado: 'GENERADA',
        estado_nombre: 'Generada',
        numero: 5121,
        numero_texto: '5121',
        generada_en: '2030-01-04T10:00:00Z',
        generada_por_nombre: 'Andrés',
        acciones: [],
        elementos: prep().elementos.map((e, i) => ({ ...e, pendiente: i ? '1.00' : '0.00' })),
      }),
    )
    montar()
    expect(await screen.findByRole('heading', { name: 'Remisión N.º 5121' })).toBeInTheDocument()
    const tabla = screen.getByRole('region', { name: 'Elementos de la remisión' })
    expect(within(tabla).getAllByRole('row')[2]).toHaveTextContent('Tubo')
    expect(within(tabla).getAllByRole('row')[2]).toHaveTextContent('1')
    expect(screen.queryByRole('button', { name: /Guardar|Generar|Descartar/ })).toBeNull()
  })

  it('generar: hay que guardar antes; sugiere «última» cuando se envía todo y manda la versión', async () => {
    api.get.mockResolvedValue(prep())
    api.patch.mockResolvedValue(prep({ version: 3, elementos: prep().elementos.slice(0, 1) }))
    api.post.mockResolvedValue(
      prep({
        estado: 'GENERADA',
        estado_nombre: 'Generada',
        numero: 5121,
        numero_texto: '5121',
        acciones: [],
        version: 4,
      }),
    )
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Eliminar 200' }))
    expect(screen.getByRole('button', { name: 'Generar remisión' })).toBeDisabled()
    expect(screen.getByText('Guarda los cambios antes de generar la remisión.')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    await waitFor(() => expect(screen.getByRole('button', { name: 'Generar remisión' })).toBeEnabled())
    await userEvent.click(screen.getByRole('button', { name: 'Generar remisión' }))
    const d = screen.getByRole('dialog')
    // Falta el tubo: no la propone como última
    expect(within(d).getByRole('checkbox')).not.toBeChecked()
    expect(within(d).getByText(/Todavía queda algo pendiente/)).toBeInTheDocument()
    await userEvent.click(within(d).getByRole('button', { name: 'Generar' }))
    expect(api.post).toHaveBeenCalledWith('/despachos/r1/generar/', { version: 3, es_ultima: false })
    expect(await screen.findByRole('heading', { name: 'Remisión N.º 5121' })).toBeInTheDocument()
  })

  it('generar con todo lo que falta la propone como la última', async () => {
    api.get.mockResolvedValue(prep())
    api.post.mockResolvedValue(prep({ estado: 'GENERADA', numero_texto: '5122', acciones: [] }))
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Generar remisión' }))
    const d = screen.getByRole('dialog')
    expect(within(d).getByRole('checkbox')).toBeChecked()
    await userEvent.click(within(d).getByRole('button', { name: 'Generar' }))
    expect(api.post).toHaveBeenCalledWith('/despachos/r1/generar/', { version: 2, es_ultima: true })
  })

  it('despachar (#43): conductor obligatorio, sugiere los ya usados y queda en la remisión', async () => {
    const generada = prep({
      estado: 'GENERADA',
      estado_nombre: 'Generada',
      numero: 5121,
      numero_texto: '5121',
      acciones: ['despachar'],
      version: 4,
    })
    api.get.mockImplementation(async (r) => (r.startsWith('/despachos/conductores/') ? ['Juan Pérez'] : generada))
    api.post.mockResolvedValue({
      ...generada,
      estado: 'DESPACHADA',
      estado_nombre: 'Despachada',
      acciones: [],
      conductor: 'Juan Pérez',
      despachada_en: '2030-01-05T08:00:00Z',
      despachada_por_nombre: 'Andrés',
    })
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Despachar' }))
    expect(await screen.findByText('Escribe el nombre de quien lleva la remisión.')).toBeInTheDocument()
    expect(api.post).not.toHaveBeenCalled()
    await userEvent.type(screen.getByLabelText(/Conductor/), 'Ju')
    await userEvent.click(await screen.findByRole('option', { name: 'Juan Pérez' }))
    await userEvent.click(screen.getByRole('button', { name: 'Despachar' }))
    expect(api.post).toHaveBeenCalledWith('/despachos/r1/despachar/', { version: 4, conductor: 'Juan Pérez' })
    expect(await screen.findByText(/con Juan Pérez el/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Despachar' })).toBeNull()
  })
})
