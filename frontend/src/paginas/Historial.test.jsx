import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

// Historial de remisiones (#46): las nuevas, con búsqueda y filtros. Datos sintéticos
const app = { maestros: { proyectos: [{ id: 3, nombre: 'Obra norte' }] } }
vi.mock('../contexto.jsx', () => ({ useApp: () => app }))
const { api } = vi.hoisted(() => ({ api: { get: vi.fn() } }))
vi.mock('../api.js', async (orig) => ({ ...(await orig()), api }))
const { default: Historial } = await import('./Historial.jsx')

const fila = {
  id: 'r1',
  numero_texto: '5121',
  solicitud_numero: 'SOL-2030-0007',
  proyecto_nombre: 'Obra norte',
  generada_en: '2030-01-05T10:00:00Z',
  conductor: 'Luis',
  estado_nombre: 'Recibida con novedades',
}

beforeEach(() => vi.clearAllMocks())

describe('Historial de remisiones (#46)', () => {
  it('lista las generadas y busca; cada una abre su detalle', async () => {
    api.get.mockResolvedValue({ results: [fila], count: 1, next: null })
    render(
      <MemoryRouter>
        <Historial />
      </MemoryRouter>,
    )
    expect(await screen.findByRole('link', { name: '5121' })).toHaveAttribute('href', '/despachos/r1')
    expect(screen.getByText('Recibida con novedades')).toBeInTheDocument()
    expect(api.get).toHaveBeenCalledWith('/despachos/?generadas=1')
    await userEvent.type(screen.getByLabelText('Buscar'), 'Luis')
    await waitFor(() => expect(api.get).toHaveBeenLastCalledWith('/despachos/?generadas=1&q=Luis'))
    await userEvent.selectOptions(screen.getByLabelText('Estado'), 'ANULADA')
    await waitFor(() => expect(api.get).toHaveBeenLastCalledWith('/despachos/?generadas=1&q=Luis&estado=ANULADA'))
  })
})
