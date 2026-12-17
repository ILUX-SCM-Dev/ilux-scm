import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const permisos = new Set(['remision.ver_todas', 'remision.preparar'])
const app = { online: true, avisar: vi.fn(), puede: (p) => permisos.has(p) }
vi.mock('../contexto.jsx', () => ({ useApp: () => app }))
const { api } = vi.hoisted(() => ({ api: { get: vi.fn(), post: vi.fn() } }))
vi.mock('../api.js', async (orig) => ({ ...(await orig()), api }))
const { default: DespachosDeSolicitud } = await import('./DespachosDeSolicitud.jsx')

const sol = (estado = 'AUTORIZADA') => ({ id: 's1', estado, version: 4 })
const montar = (s) =>
  render(
    <MemoryRouter initialEntries={['/solicitudes/s1']}>
      <Routes>
        <Route path="/solicitudes/:id" element={<DespachosDeSolicitud s={s} />} />
        <Route path="/despachos/:id" element={<p>PREPARAR</p>} />
      </Routes>
    </MemoryRouter>,
  )

describe('Despacho en el detalle de la solicitud (#40)', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    permisos.add('remision.preparar')
  })

  it('almacén prepara el despacho de una autorizada', async () => {
    api.get.mockResolvedValue({ results: [] })
    api.post.mockResolvedValue({ id: 'r1' })
    montar(sol())
    expect(await screen.findByText('Todavía no hay despachos.')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: /Preparar despacho/ }))
    expect(api.post).toHaveBeenCalledWith('/despachos/', { solicitud: 's1' })
    expect(await screen.findByText('PREPARAR')).toBeInTheDocument()
  })

  it('con una preparación abierta ofrece seguir en ella', async () => {
    api.get.mockResolvedValue({
      results: [
        {
          id: 'r1',
          numero: null,
          estado: 'EN_PREPARACION',
          estado_nombre: 'En preparación',
          total_elementos: 2,
          creada_por_nombre: 'Andrés',
          creada_en: '2030-01-03T10:00:00Z',
        },
      ],
    })
    montar(sol('EN_PROCESO_DESPACHO'))
    expect(await screen.findByRole('button', { name: /Seguir preparando/ })).toBeInTheDocument()
    expect(screen.getByText(/En preparación · 2 elementos · Andrés/)).toBeInTheDocument()
  })

  it('la líder ve los despachos pero no prepara', async () => {
    permisos.delete('remision.preparar')
    api.get.mockResolvedValue({ results: [] })
    montar(sol())
    await screen.findByText('Todavía no hay despachos.')
    expect(screen.queryByRole('button', { name: /Preparar/ })).toBeNull()
  })

  it('antes de autorizar no aparece', () => {
    montar(sol('EN_REVISION'))
    expect(screen.queryByText('Despacho')).toBeNull()
    expect(api.get).not.toHaveBeenCalled()
  })
})
