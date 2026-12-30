import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const permisos = new Set(['remision.ver_todas', 'remision.preparar'])
const app = { online: true, avisar: vi.fn(), puede: (p) => permisos.has(p) }
vi.mock('../contexto.jsx', () => ({ useApp: () => app }))
const { api, descargar } = vi.hoisted(() => ({ api: { get: vi.fn(), post: vi.fn() }, descargar: vi.fn() }))
vi.mock('../api.js', async (orig) => ({ ...(await orig()), api, descargar }))
const { default: DespachosDeSolicitud } = await import('./DespachosDeSolicitud.jsx')

// Lista de despachos y saldo, según la ruta
function rutas(lista, saldo = { elementos: [], remisiones: 0, puede_cerrar: false }) {
  api.get.mockImplementation(async (r) => (r.startsWith('/despachos/saldo/') ? saldo : { results: lista }))
}

const sol = (estado = 'AUTORIZADA') => ({ id: 's1', estado, version: 4, numero_mostrado: 'SOL-2030-0007' })
const montar = (s, onCambio) =>
  render(
    <MemoryRouter initialEntries={['/solicitudes/s1']}>
      <Routes>
        <Route path="/solicitudes/:id" element={<DespachosDeSolicitud s={s} onCambio={onCambio} />} />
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
    rutas([])
    api.post.mockResolvedValue({ id: 'r1' })
    montar(sol())
    expect(await screen.findByText('Todavía no hay despachos.')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: /Preparar despacho/ }))
    expect(api.post).toHaveBeenCalledWith('/despachos/', { solicitud: 's1' })
    expect(await screen.findByText('PREPARAR')).toBeInTheDocument()
  })

  it('con una preparación abierta ofrece seguir en ella', async () => {
    rutas([
      {
        id: 'r1',
        numero: null,
        estado: 'EN_PREPARACION',
        estado_nombre: 'En preparación',
        total_elementos: 2,
        creada_por_nombre: 'Andrés',
        creada_en: '2030-01-03T10:00:00Z',
      },
    ])
    montar(sol('EN_PROCESO_DESPACHO'))
    expect(await screen.findByRole('button', { name: /Seguir preparando/ })).toBeInTheDocument()
    expect(screen.getByRole('listitem')).toHaveTextContent(/Todavía no se puede recibir.*2 elementos · Andrés/)
  })

  it('la líder ve los despachos pero no prepara', async () => {
    permisos.delete('remision.preparar')
    rutas([])
    montar(sol())
    await screen.findByText('Todavía no hay despachos.')
    expect(screen.queryByRole('button', { name: /Preparar/ })).toBeNull()
  })

  it('antes de autorizar no aparece', () => {
    montar(sol('EN_REVISION'))
    expect(screen.queryByText('Despacho')).toBeNull()
    expect(api.get).not.toHaveBeenCalled()
  })

  it('muestra el saldo entre todas las remisiones (#42)', async () => {
    rutas([], {
      remisiones: 2,
      puede_cerrar: false,
      elementos: [
        {
          material: 1,
          codigo: '100',
          nombre: 'Cable',
          unidad: 'MT',
          pedido: '12.50',
          enviado: '7.50',
          pendiente: '5.00',
        },
        {
          material: 3,
          codigo: '300',
          nombre: 'Cinta',
          unidad: 'UND',
          pedido: '0.00',
          enviado: '1.00',
          pendiente: '0.00',
        },
      ],
    })
    montar(sol('EN_PROCESO_DESPACHO'))
    const tabla = await screen.findByRole('region', { name: 'Saldo de la solicitud' })
    const filas = within(tabla).getAllByRole('row')
    expect(filas[1]).toHaveTextContent(/Cable.*12,5.*7,5.*5/)
    expect(filas[2]).toHaveTextContent('Agregado por almacén')
    expect(screen.getByText(/2 remisiones/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Cerrar despacho' })).toBeNull()
  })

  it('el operativo ve el saldo de su solicitud, sin la lista ni botones', async () => {
    permisos.clear()
    rutas([], {
      remisiones: 1,
      puede_cerrar: false,
      elementos: [
        { material: 1, codigo: '100', nombre: 'Cable', unidad: 'MT', pedido: '1', enviado: '1', pendiente: '0' },
      ],
    })
    montar(sol('REMISIONADA'))
    expect(await screen.findByRole('region', { name: 'Saldo de la solicitud' })).toBeInTheDocument()
    expect(api.get).toHaveBeenCalledTimes(1) // solo el saldo
    expect(screen.queryByRole('button')).toBeNull()
    permisos.add('remision.ver_todas')
  })

  it('AUD-106: el operativo ve las remisiones de su solicitud, con conductor, estado y PDF, sin acciones', async () => {
    permisos.clear()
    permisos.add('remision.ver_propias')
    descargar.mockResolvedValue()
    rutas([
      {
        id: 'r1',
        numero_texto: '5121',
        estado: 'DESPACHADA',
        estado_nombre: 'Despachada',
        conductor: 'Luis',
        total_elementos: 2,
        creada_por_nombre: 'Andrés',
        generada_en: '2030-01-03T10:00:00Z',
      },
    ])
    montar(sol('EN_PROCESO_DESPACHO'))
    expect(await screen.findByRole('link', { name: 'Remisión 5121' })).toHaveAttribute('href', '/despachos/r1')
    expect(screen.getByRole('listitem')).toHaveTextContent(/Despachada ?Ya se puede recibir\..*la lleva Luis/) // AUD-115
    await userEvent.click(screen.getByRole('button', { name: 'PDF de la remisión 5121' }))
    expect(descargar).toHaveBeenCalledWith('/despachos/r1/pdf/')
    expect(screen.getAllByRole('button')).toHaveLength(1)
    permisos.clear()
    permisos.add('remision.ver_todas')
  })

  it('cerrar el despacho con algo pendiente pide motivo y manda la versión de la solicitud', async () => {
    const onCambio = vi.fn()
    rutas([], {
      remisiones: 1,
      puede_cerrar: true,
      elementos: [
        { material: 2, codigo: '200', nombre: 'Tubo', unidad: 'UND', pedido: '4', enviado: '0', pendiente: '4' },
      ],
    })
    api.post.mockResolvedValue({ estado: 'REMISIONADA' })
    montar(sol('EN_PROCESO_DESPACHO'), onCambio)
    await userEvent.click(await screen.findByRole('button', { name: 'Cerrar despacho' }))
    const d = screen.getByRole('dialog')
    expect(within(d).getByText('Queda sin enviar:')).toBeInTheDocument()
    expect(within(d).getByRole('listitem')).toHaveTextContent('Tubo: 4 UND') // AUD-112: por su nombre
    await userEvent.click(within(d).getByRole('button', { name: 'Cerrar despacho' }))
    expect(within(d).getByRole('alert')).toHaveTextContent('escribe por qué')
    expect(api.post).not.toHaveBeenCalled()
    await userEvent.type(within(d).getByLabelText('Motivo'), 'El cliente ya no lo necesita')
    await userEvent.click(within(d).getByRole('button', { name: 'Cerrar despacho' }))
    expect(api.post).toHaveBeenCalledWith('/despachos/cerrar/', {
      solicitud: 's1',
      version: 4,
      motivo: 'El cliente ya no lo necesita',
    })
    await waitFor(() => expect(onCambio).toHaveBeenCalled())
  })

  it('AUD-38: se actualiza solo con la versión nueva de la solicitud y con avisos de sus remisiones', async () => {
    const r1 = { id: 'r1', numero_texto: '5121', estado: 'GENERADA', estado_nombre: 'Generada', total_elementos: 1 }
    const saldo = (falta) => ({
      elementos: [
        { material: 1, codigo: '100', nombre: 'Cable', unidad: 'UND', pedido: '100', enviado: '0', pendiente: falta },
      ],
      remisiones: 1,
      puede_cerrar: true,
    })
    rutas([r1], saldo('60'))
    const { rerender } = montar(sol('EN_PROCESO_DESPACHO'))
    expect(await screen.findByText('60')).toBeInTheDocument()
    // Otra remisión parcial de 30 en otro dispositivo: la solicitud sube de versión
    rutas([r1], saldo('30'))
    rerender(
      <MemoryRouter initialEntries={['/solicitudes/s1']}>
        <Routes>
          <Route
            path="/solicitudes/:id"
            element={<DespachosDeSolicitud s={{ ...sol('EN_PROCESO_DESPACHO'), version: 5 }} />}
          />
        </Routes>
      </MemoryRouter>,
    )
    expect(await screen.findByText('30')).toBeInTheDocument()
    // Despachar no sube la versión, pero llega el aviso de esa remisión
    rutas([{ ...r1, estado: 'DESPACHADA', estado_nombre: 'Despachada', conductor: 'Ana' }], saldo('30'))
    window.dispatchEvent(new CustomEvent('ilux:aviso', { detail: { tipo: 'remision.cambio', id: 'r1' } }))
    expect(await screen.findByText('Despachada')).toHaveClass('estado')
    expect(screen.getByRole('listitem')).toHaveTextContent(/Ya se puede recibir\..*1 elemento · la lleva Ana/) // AUD-111
  })

  it('AUD-38: una respuesta vieja que llega tarde no pisa el saldo nuevo', async () => {
    const pendientes = []
    api.get.mockImplementation((r) => new Promise((ok) => pendientes.push({ r, ok })))
    montar(sol('EN_PROCESO_DESPACHO'))
    await waitFor(() => expect(pendientes).toHaveLength(2))
    window.dispatchEvent(new CustomEvent('ilux:aviso', { detail: { tipo: 'reconexion' } }))
    await waitFor(() => expect(pendientes).toHaveLength(4))
    const fila = (falta) => ({
      elementos: [
        { material: 1, codigo: '100', nombre: 'Cable', unidad: 'UND', pedido: '100', enviado: '0', pendiente: falta },
      ],
      remisiones: 1,
      puede_cerrar: false,
    })
    // Responde primero la nueva y después la vieja
    pendientes[2].ok({ results: [] })
    pendientes[3].ok(fila('30'))
    expect(await screen.findByText('30')).toBeInTheDocument()
    pendientes[0].ok({ results: [] })
    pendientes[1].ok(fila('60'))
    await new Promise((r) => setTimeout(r, 0))
    expect(screen.queryByText('60')).toBeNull()
  })

  it('AUD-35: cerrar con el saldo que se vio; si la solicitud cambió, no deja confirmar', async () => {
    rutas([], { elementos: [], remisiones: 1, puede_cerrar: true })
    const vista = (v) => (
      <MemoryRouter initialEntries={['/solicitudes/s1']}>
        <Routes>
          <Route
            path="/solicitudes/:id"
            element={<DespachosDeSolicitud s={{ ...sol('EN_PROCESO_DESPACHO'), version: v }} />}
          />
        </Routes>
      </MemoryRouter>
    )
    const { rerender } = render(vista(4))
    await userEvent.click(await screen.findByRole('button', { name: 'Cerrar despacho' }))
    rerender(vista(5))
    const dialogo = screen.getByRole('dialog')
    expect(
      await within(dialogo).findByText(/cambió mientras tenías esto abierto \(versión 4 → 5\)/),
    ).toBeInTheDocument()
    expect(within(dialogo).getByRole('button', { name: 'Cerrar despacho' })).toBeDisabled()
    expect(api.post).not.toHaveBeenCalled()
  })
})
