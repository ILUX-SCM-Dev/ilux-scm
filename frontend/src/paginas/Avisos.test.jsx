import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const app = { marcarLeidas: vi.fn(async () => {}), puede: (a) => a === 'solicitud.crear' }
vi.mock('../contexto.jsx', () => ({ useApp: () => app }))
const { api } = vi.hoisted(() => ({ api: { get: vi.fn() } }))
vi.mock('../api.js', async (orig) => ({ ...(await orig()), api }))
const { default: Avisos } = await import('./Avisos.jsx')

const aviso = (id, extra = {}) => ({
  id,
  tipo: 'remision.recibida_novedades',
  objeto_id: 's1',
  texto: 'Se recibió una remisión con novedades',
  numero: 'SOL-2030-0001',
  creada: '2030-01-07T15:00:00Z',
  leida_en: null,
  ...extra,
})
const pagina = (results, extra = {}) => ({ count: results.length, next: null, no_leidas: 1, results, ...extra })
const pedidas = () => api.get.mock.calls.map(([p]) => p)
const montar = () =>
  render(
    <MemoryRouter initialEntries={['/avisos']}>
      <Routes>
        <Route path="/avisos" element={<Avisos />} />
        <Route path="/solicitudes/:id" element={<p>SOLICITUD</p>} />
      </Routes>
    </MemoryRouter>,
  )

describe('Centro de avisos (#55)', () => {
  beforeEach(() => {
    api.get.mockReset()
    app.marcarLeidas.mockClear()
  })

  it('empieza por los sin leer; «Todos» pide también los leídos', async () => {
    api.get.mockResolvedValue(pagina([aviso(1)]))
    montar()
    expect(
      await screen.findByRole('button', { name: /^Se recibió una remisión con novedades · SOL-2030-0001/ }),
    ).toBeInTheDocument()
    expect(screen.getByText('SOL-2030-0001')).toHaveClass('sin-corte') // AUD-111: no se parte en el guion
    expect(pedidas()).toEqual(['/notificaciones/bandeja/?estado=no_leidas'])
    await userEvent.click(screen.getByRole('tab', { name: 'Todos' }))
    await waitFor(() => expect(pedidas().at(-1)).toBe('/notificaciones/bandeja/'))
  })

  it('abrir un aviso lo marca leído y lleva a su solicitud', async () => {
    api.get.mockResolvedValue(pagina([aviso(7)]))
    montar()
    await userEvent.click(await screen.findByRole('button', { name: /con novedades · SOL-2030-0001/ }))
    expect(app.marcarLeidas).toHaveBeenCalledWith([7])
    expect(screen.getByText('SOLICITUD')).toBeInTheDocument()
  })

  it('marcar todos usa la misma acción de la campana y vuelve a pedir la lista', async () => {
    api.get.mockResolvedValue(pagina([aviso(1), aviso(2)], { no_leidas: 2 }))
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Marcar todos como leídos (2)' }))
    expect(app.marcarLeidas).toHaveBeenCalledWith()
    await waitFor(() => expect(api.get).toHaveBeenCalledTimes(2))
  })

  it('«Cargar más» pide la página siguiente y no repite avisos', async () => {
    api.get.mockImplementation(async (p) =>
      p.includes('page=2')
        ? pagina([aviso(2), aviso(1)], { count: 3 })
        : pagina([aviso(3), aviso(2)], {
            count: 3,
            next: 'http://x/api/notificaciones/bandeja/?estado=no_leidas&page=2',
          }),
    )
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Cargar más (1 restantes)' }))
    await waitFor(() => expect(screen.getAllByRole('button', { name: /con novedades/ })).toHaveLength(3))
    expect(pedidas()).toContain('/notificaciones/bandeja/?estado=no_leidas&page=2')
  })

  it('sin avisos sin leer lo dice', async () => {
    api.get.mockResolvedValue(pagina([], { no_leidas: 0 }))
    montar()
    expect(await screen.findByText('No tienes avisos sin leer')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Marcar todos/ })).toBeNull()
  })

  it('un aviso en vivo vuelve a pedir la lista; uno de refresco no', async () => {
    api.get.mockResolvedValue(pagina([aviso(1)]))
    montar()
    await screen.findByText(/con novedades/)
    window.dispatchEvent(new CustomEvent('ilux:aviso', { detail: { tipo: 'solicitud.cambio', id: 's1' } }))
    window.dispatchEvent(new CustomEvent('ilux:aviso', { detail: { tipo: 'remision.recibida', id: 's1' } }))
    await waitFor(() => expect(api.get).toHaveBeenCalledTimes(2))
  })
})
