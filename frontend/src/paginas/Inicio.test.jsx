import { render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import { menuDe } from '../componentes/menu.js'

let permisos = []
let empresa = {}
vi.mock('../contexto.jsx', () => ({
  useApp: () => ({
    user: { nombre: 'Prueba', perfil: 'X', perfil_nombre: 'Perfil de prueba' },
    puede: (a) => permisos.includes(a),
    empresa,
  }),
}))
vi.mock('../componentes/EsperaPorTi.jsx', () => ({ default: () => null })) // tiene sus pruebas
const { default: Inicio } = await import('./Inicio.jsx')

const abrir = (lista, falta) => {
  permisos = lista
  empresa = { nombre: 'Mi empresa', falta_identidad: falta }
  render(<Inicio />, { wrapper: MemoryRouter })
}

describe('aviso de identidad pendiente (AUD-88)', () => {
  it('el administrador ve qué falta y va directo a Gestión → Empresa', () => {
    abrir(['configuracion.gestionar'], ['nombre', 'logo'])
    expect(screen.getByRole('note')).toHaveTextContent('Falta el nombre y el logo de la empresa')
    expect(screen.getByRole('link', { name: 'Ponerlos en Gestión' })).toHaveAttribute('href', '/gestion?ver=empresa')
  })

  it('no sale con la identidad completa ni a los demás perfiles', () => {
    abrir(['configuracion.gestionar'], [])
    abrir(['solicitud.crear'], ['nombre', 'logo'])
    expect(screen.queryByRole('note')).toBeNull()
  })
})

describe('accesos (AUD-105)', () => {
  it('son los mismos del menú, con Reportes y Bitácora', () => {
    abrir(['solicitud.ver_todas', 'remision.ver_todas', 'reportes.ver', 'bitacora.ver', 'usuarios.gestionar'], [])
    const enlaces = within(screen.getByRole('navigation', { name: 'Accesos' })).getAllByRole('link')
    expect(enlaces.map((a) => a.getAttribute('href'))).toEqual(menuDe((a) => permisos.includes(a)).map((m) => m.ruta))
    expect(enlaces.map((a) => a.getAttribute('href'))).toEqual(
      expect.arrayContaining(['/reportes', '/bitacora', '/gestion']),
    )
  })

  it('un usuario sin perfil sabe a quién pedir ayuda', () => {
    abrir([], [])
    expect(screen.getByText(/no tiene pantallas asignadas/)).toBeInTheDocument()
  })
})
