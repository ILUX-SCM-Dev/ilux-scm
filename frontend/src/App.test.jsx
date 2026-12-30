import { render, screen } from '@testing-library/react'
import { MemoryRouter, Outlet } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

// Rutas que piden conexión (D11, regla 6 de CLAUDE.md): sin señal la pantalla lo avisa en vez de quedar a medias
const app = { user: { id: 1 }, online: false, puede: () => true }
vi.mock('./contexto.jsx', () => ({ useApp: () => app }))
vi.mock('./componentes/Layout.jsx', () => ({ default: () => <Outlet /> }))
vi.mock('./paginas/Historial.jsx', () => ({ default: () => <p>HISTORIAL</p> }))
vi.mock('./paginas/Reportes.jsx', () => ({ default: () => <p>REPORTES</p> }))
vi.mock('./paginas/Tablero.jsx', () => ({ default: () => <p>TABLERO</p> }))
vi.mock('./paginas/Inicio.jsx', () => ({ default: () => <p>INICIO</p> }))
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

describe('tablero de la directora (D32)', () => {
  const con = (...acciones) => (app.puede = (a) => acciones.includes(a))

  it('es su pantalla de inicio y pide conexión', () => {
    con('tablero.ver')
    app.online = true
    const { unmount } = abrir('/')
    expect(screen.getByText('TABLERO')).toBeInTheDocument()
    unmount()
    app.online = false
    abrir('/tablero')
    expect(screen.getByText('Esta pantalla requiere conexión')).toBeInTheDocument()
  })

  it('sin el permiso no se abre ni escribiendo la dirección', () => {
    con('solicitud.ver')
    app.online = true
    abrir('/tablero')
    expect(screen.queryByText('TABLERO')).toBeNull()
  })
})
