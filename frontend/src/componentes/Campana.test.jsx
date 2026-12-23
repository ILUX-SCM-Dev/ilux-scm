import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

const app = {
  notificaciones: {
    no_leidas: 1,
    results: [
      {
        id: 3,
        tipo: 'solicitud.devuelta',
        objeto_id: 'u1',
        texto: 'Te devolvieron una solicitud para corregir',
        numero: 'SOL-2030-0001',
        creada: '2030-01-01T10:00:00Z',
        leida_en: null,
      },
      {
        id: 2,
        tipo: 'solicitud.enviada',
        texto: 'Nueva solicitud para revisar',
        numero: '',
        creada: '2030-01-01T09:00:00Z',
        leida_en: '2030-01-01T09:30:00Z',
      },
    ],
  },
  marcarLeidas: vi.fn(),
  puede: (a) => a === 'solicitud.crear',
}
vi.mock('../contexto.jsx', () => ({ useApp: () => app }))
const { default: Campana } = await import('./Campana.jsx')

describe('Campana de notificaciones (#66)', () => {
  it('muestra cuántas faltan, la lista, marca leída al abrir y lleva al detalle de la solicitud', async () => {
    render(
      <MemoryRouter>
        <Routes>
          <Route path="/" element={<Campana />} />
          <Route path="/solicitudes/u1" element={<p>MIS SOLICITUDES</p>} />
        </Routes>
      </MemoryRouter>,
    )
    const boton = screen.getByRole('button', { name: 'Notificaciones: 1 sin leer' })
    await userEvent.click(boton)
    expect(screen.getByRole('dialog', { name: 'Notificaciones' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: /Marcar todas/ }))
    expect(app.marcarLeidas).toHaveBeenCalledWith()
    await userEvent.click(screen.getByRole('button', { name: /corregir · SOL-2030-0001/ }))
    expect(app.marcarLeidas).toHaveBeenLastCalledWith([3])
    expect(screen.getByText('MIS SOLICITUDES')).toBeInTheDocument()
  })

  it('#55: «Ver todos los avisos» lleva a la bandeja y cierra el panel', async () => {
    render(
      <MemoryRouter>
        <Routes>
          <Route path="/" element={<Campana />} />
          <Route path="/avisos" element={<p>BANDEJA</p>} />
        </Routes>
      </MemoryRouter>,
    )
    await userEvent.click(screen.getByRole('button', { name: 'Notificaciones: 1 sin leer' }))
    await userEvent.click(screen.getByRole('link', { name: 'Ver todos los avisos' }))
    expect(screen.getByText('BANDEJA')).toBeInTheDocument()
  })
})
