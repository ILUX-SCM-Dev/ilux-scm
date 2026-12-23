import { render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const app = { online: true }
vi.mock('../contexto.jsx', () => ({ useApp: () => app }))
const { api } = vi.hoisted(() => ({ api: { get: vi.fn() } }))
vi.mock('../api.js', async (orig) => ({ ...(await orig()), api }))
const { default: HistorialCambios } = await import('./HistorialCambios.jsx')

const reg = (accion, accion_nombre, cambios, extra = {}) => ({
  fecha: '2030-01-03T15:00:00Z',
  usuario_nombre: 'Andrés',
  accion,
  accion_nombre,
  cambios,
  detalle: '',
  ...extra,
})

describe('Historial de un documento (#165)', () => {
  beforeEach(() => {
    api.get.mockReset()
    app.online = true
  })

  it('pide la ruta que le dan y muestra el antes y el después de toda acción, no solo de «Modificó»', async () => {
    api.get.mockResolvedValue([
      reg('CREAR', 'Creó', { solicitud: 'SOL-2030-0007', elementos: [null, ['100 × 5', '200 × 2']] }),
      reg('GENERAR', 'Generó', { numero: '5121', elementos: ['100 × 5', '200 × 2'], es_ultima: false }),
      reg('DESPACHAR', 'Despachó', { estado: ['Generada', 'Despachada'], conductor: [null, 'Luis'] }),
      reg('ANULAR', 'Anuló', { estado: ['Despachada', 'Anulada'] }, { detalle: 'Obra equivocada' }),
    ])
    render(<HistorialCambios ruta="/despachos/r1/historial/" version={4} />)
    expect(await screen.findByRole('heading', { name: 'Cambios registrados' })).toBeInTheDocument()
    expect(api.get).toHaveBeenCalledWith('/despachos/r1/historial/')
    expect(screen.getByText('Generada → Despachada')).toBeInTheDocument()
    expect(screen.getByText('— → Luis')).toBeInTheDocument()
    // Una lista de dos elementos no se lee como «antes → después»
    expect(screen.getAllByText('100 × 5, 200 × 2').length).toBeGreaterThan(0)
    expect(screen.queryByText('100 × 5 → 200 × 2')).not.toBeInTheDocument()
    expect(screen.getByText(/Anuló: Obra equivocada/)).toBeInTheDocument()
    // Lo que se crea guarda la foto completa: va plegado
    expect(screen.getByText('Ver lo que quedó registrado')).toBeInTheDocument()
  })

  it('sin registros no muestra nada', async () => {
    api.get.mockResolvedValue([])
    const { container } = render(<HistorialCambios ruta="/despachos/r1/historial/" version={1} />)
    await vi.waitFor(() => expect(api.get).toHaveBeenCalled())
    expect(container).toBeEmptyDOMElement()
  })

  it('sin conexión no pide nada y avisa que necesita señal', () => {
    app.online = false
    render(<HistorialCambios ruta="/despachos/r1/historial/" version={1} />)
    expect(screen.getByText('Sin conexión: el historial necesita señal.')).toBeInTheDocument()
    expect(api.get).not.toHaveBeenCalled()
  })
})
