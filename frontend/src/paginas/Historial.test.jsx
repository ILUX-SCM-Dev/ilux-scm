import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

// Historial de remisiones (#46): las nuevas, con búsqueda y filtros. Datos sintéticos
const app = {
  maestros: { proyectos: [{ id: 3, nombre: 'Obra norte' }], clientes: [{ id: 4, nombre: 'Cliente Demo' }] },
}
const archivados = { proyectos: [{ id: 70, nombre: 'Obra vieja' }], clientes: [{ id: 30, nombre: 'Cliente viejo' }] }
vi.mock('../componentes/useArchivados.js', () => ({ useArchivados: () => archivados })) // cómo se piden: en su prueba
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

  it('#171: filtra por cliente, por quién recibió y por la fecha de recepción, y dice quién la recibió', async () => {
    api.get.mockImplementation(async (ruta) =>
      ruta === '/reportes/personas/'
        ? { solicitantes: [], receptores: [{ id: 9, nombre: 'Ana Ruiz' }] }
        : {
            results: [
              { ...fila, recibida_por_nombre: 'Ana Ruiz', recibida_el: '2030-01-06T15:00:00-05:00' },
              { ...fila, id: 'r2', numero_texto: '5122', recibida_por_nombre: '', recibida_el: null },
            ],
            count: 2,
            next: null,
          },
    )
    render(
      <MemoryRouter>
        <Historial />
      </MemoryRouter>,
    )
    const filas = await screen.findAllByRole('row')
    expect(filas[1]).toHaveTextContent('Ana Ruiz')
    expect(filas[2]).toHaveTextContent('—')
    await userEvent.selectOptions(screen.getByLabelText('Cliente'), '4')
    await userEvent.selectOptions(await screen.findByRole('combobox', { name: 'Recibió' }), 'Ana Ruiz')
    await userEvent.type(screen.getByLabelText('Recibida desde'), '2030-01-06')
    await userEvent.type(screen.getByLabelText('Recibida hasta'), '2030-01-07')
    await waitFor(() =>
      expect(api.get).toHaveBeenLastCalledWith(
        '/despachos/?generadas=1&cliente=4&receptor=9&recibida_desde=2030-01-06&recibida_hasta=2030-01-07',
      ),
    )
  })

  it('D32: abre con el filtro de una cifra del tablero y deja quitarlo', async () => {
    api.get.mockResolvedValue({ results: [fila], count: 1, next: null })
    render(
      <MemoryRouter initialEntries={['/remisiones?anulada_desde=2030-01-01&anulada_hasta=2030-01-01']}>
        <Historial />
      </MemoryRouter>,
    )
    await waitFor(() =>
      expect(api.get).toHaveBeenCalledWith('/despachos/?generadas=1&anulada_desde=2030-01-01&anulada_hasta=2030-01-01'),
    )
    expect(await screen.findByText('1 remisión')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Quitar el filtro: Anuladas el 01/01/2030' }))
    await waitFor(() => expect(api.get).toHaveBeenLastCalledWith('/despachos/?generadas=1'))
  })
})

it('AUD-138: los archivados salen aparte y sirven para filtrar', async () => {
  api.get.mockResolvedValue({ results: [], count: 0, next: null })
  render(<Historial />, { wrapper: MemoryRouter })
  for (const [campo, nombre] of [
    ['Proyecto', 'Obra vieja'],
    ['Cliente', 'Cliente viejo'],
  ]) {
    const opcion = within(screen.getByLabelText(campo)).getByRole('option', { name: nombre })
    expect(opcion.closest('optgroup')).toHaveAttribute('label', 'Archivados')
  }
  await userEvent.selectOptions(screen.getByLabelText('Proyecto'), 'Obra vieja')
  await waitFor(() => expect(api.get).toHaveBeenLastCalledWith('/despachos/?generadas=1&proyecto=70'))
})
