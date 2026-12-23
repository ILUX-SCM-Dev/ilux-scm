import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

// El menú muestra solo lo que el perfil puede hacer (#19). El contexto se reemplaza por uno de prueba.
let permisos = []
vi.mock('../contexto.jsx', () => ({
  useApp: () => ({
    user: { nombre: 'Prueba', perfil: 'X', perfil_nombre: 'Perfil de prueba', permisos },
    puede: (a) => permisos.includes(a),
    salir: () => {},
    online: true,
    cola: [],
    toast: null,
    notificaciones: { no_leidas: 0, results: [] },
    marcarLeidas: () => {},
  }),
}))

const { default: Layout } = await import('./Layout.jsx')

function menu(lista) {
  permisos = lista
  render(
    <MemoryRouter>
      <Layout />
    </MemoryRouter>,
  )
  const nav = screen.queryByRole('navigation', { name: 'Principal' })
  return nav ? Array.from(nav.querySelectorAll('a'), (a) => a.textContent) : []
}

describe('menú por perfil', () => {
  it('almacén: bandeja, historial y reportes (#53); sin la remisión vieja, herramientas ni panel (#46, fase 2)', () => {
    expect(
      menu([
        'solicitud.ver_autorizadas',
        'remision.preparar',
        'remision.ver_todas',
        'reportes.ver',
        'herramientas.devolver',
      ]),
    ).toEqual(['Bandeja', 'Historial', 'Reportes'])
  })

  it('líder: además, gestión', () => {
    expect(menu(['remision.ver_todas', 'reportes.ver', 'catalogo.gestionar', 'proyectos.gestionar'])).toEqual([
      'Historial',
      'Reportes',
      'Gestión',
    ])
  })

  it('líder, director y administrador: la bitácora (#166), después de reportes y antes de gestión', () => {
    expect(menu(['reportes.ver', 'bitacora.ver', 'catalogo.gestionar'])).toEqual(['Reportes', 'Bitácora', 'Gestión'])
  })

  it('con solo la bitácora también hay menú (#166)', () => {
    expect(menu(['bitacora.ver'])).toEqual(['Bitácora'])
  })

  it('almacén y operativo: sin bitácora (#166)', () => {
    expect(menu(['remision.ver_todas', 'reportes.ver', 'solicitud.crear'])).not.toContain('Bitácora')
  })

  it('líder, director y administrador: el panel de solicitudes (#33)', () => {
    expect(menu(['solicitud.ver_todas'])).toEqual(['Solicitudes'])
  })

  it('operativo: sus solicitudes (#31) y recibir (#48), nada del prototipo', () => {
    expect(menu(['solicitud.crear', 'remision.recibir'])).toEqual(['Mis solicitudes', 'Recibir'])
  })

  it('muestra el nombre del perfil', () => {
    menu([])
    expect(screen.getByText('Perfil de prueba')).toBeInTheDocument()
  })
})
