import { render, screen } from '@testing-library/react'
import { MemoryRouter, Outlet } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

// Rutas que piden conexión (D11, regla 6 de CLAUDE.md): sin señal la pantalla lo avisa en vez de quedar a medias
const app = { user: { id: 1 }, online: false, puede: () => true }
vi.mock('./contexto.jsx', () => ({ useApp: () => app }))
vi.mock('./componentes/Layout.jsx', () => ({ default: () => <Outlet /> }))
vi.mock('./paginas/Historial.jsx', () => ({ default: () => <p>HISTORIAL</p> }))
vi.mock('./paginas/Reportes.jsx', () => ({ default: () => <p>REPORTES</p> }))
const { default: App } = await import('./App.jsx')

const abrir = (ruta) =>
  render(
    <MemoryRouter initialEntries={[ruta]}>
      <App />
    </MemoryRouter>,
  )

describe('pantallas que requieren conexión', () => {
  it('#171: el historial de remisiones avisa sin señal y se ve con señal', () => {
    app.online = false
    const { unmount } = abrir('/remisiones')
    expect(screen.getByText('Esta pantalla requiere conexión')).toBeInTheDocument()
    expect(screen.queryByText('HISTORIAL')).toBeNull()
    unmount()
    app.online = true
    abrir('/remisiones')
    expect(screen.getByText('HISTORIAL')).toBeInTheDocument()
  })

  it('los reportes ya lo hacían', () => {
    app.online = false
    abrir('/reportes')
    expect(screen.getByText('Esta pantalla requiere conexión')).toBeInTheDocument()
  })
})
