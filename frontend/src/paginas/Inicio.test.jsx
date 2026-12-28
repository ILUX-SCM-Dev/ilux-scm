import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

let permisos = []
let empresa = {}
vi.mock('../contexto.jsx', () => ({
  useApp: () => ({
    user: { nombre: 'Prueba', perfil: 'X', perfil_nombre: 'Perfil de prueba' },
    puede: (a) => permisos.includes(a),
    empresa,
  }),
}))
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
