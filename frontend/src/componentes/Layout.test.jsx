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

function menu(lista, direccion = '/') {
  permisos = lista
  render(
    <MemoryRouter initialEntries={[direccion]}>
      <Layout />
    </MemoryRouter>,
  )
  const nav = screen.queryByRole('navigation', { name: 'Principal' })
  // En el celular el nombre puede ser más corto; aquí se compara el completo
  return nav ? Array.from(nav.querySelectorAll('a'), (a) => a.querySelector('span:not(.solo-celular)').textContent) : []
}

describe('sección resaltada (AUD-97)', () => {
  const activa = (lista, direccion) => {
    menu(lista, direccion)
    return screen
      .getAllByRole('link')
      .filter((a) => a.getAttribute('aria-current') === 'page')
      .map((a) => a.getAttribute('href'))
  }
  const ALMACEN = ['solicitud.ver_autorizadas', 'remision.ver_todas', 'reportes.ver']
  const LIDER = ['solicitud.ver_todas', 'remision.ver_todas', 'bitacora.ver']

  it.each([
    ['almacén en una solicitud', ALMACEN, '/solicitudes/abc', '/bandeja'],
    ['almacén en una remisión', ALMACEN, '/despachos/abc', '/remisiones'],
    ['líder y director en una solicitud', LIDER, '/solicitudes/abc', '/panel-solicitudes'],
    ['líder y director en una remisión', LIDER, '/despachos/abc', '/remisiones'],
    ['operativo en su solicitud', ['solicitud.crear', 'remision.recibir'], '/solicitudes/abc', '/solicitudes'],
    ['operativo con un QR', ['solicitud.crear', 'remision.recibir'], '/r/token', '/recibir'],
  ])('%s', (_, lista, direccion, esperada) => expect(activa(lista, direccion)).toEqual([esperada]))

  it('en Inicio o en Avisos no se resalta ninguna', () => {
    expect(activa(LIDER, '/avisos')).toEqual([])
  })
})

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
    expect(document.querySelector('.nav .solo-celular')).toHaveTextContent(/^Solicitudes$/) // AUD-96
  })

  it('muestra el nombre del perfil', () => {
    menu([])
    expect(screen.getByText('Perfil de prueba')).toBeInTheDocument()
  })
})
