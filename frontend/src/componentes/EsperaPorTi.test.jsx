import { render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api.js'
import { guardarEnLista } from '../solicitudes/lista.js'
import { borrarTodo, marcaSesion } from '../sinconexion/almacen.js'

let permisos = []
const app = { user: { id: 5 }, online: true, cola: [], puede: (a) => permisos.includes(a) }
vi.mock('../contexto.jsx', () => ({ useApp: () => app }))
const { api } = vi.hoisted(() => ({ api: { get: vi.fn() } }))
vi.mock('../api.js', async (orig) => ({ ...(await orig()), api }))
const { default: EsperaPorTi } = await import('./EsperaPorTi.jsx')

const abrir = (lista) => {
  permisos = lista
  return render(<EsperaPorTi />, { wrapper: MemoryRouter })
}

beforeEach(async () => {
  await borrarTodo()
  vi.clearAllMocks()
  app.cola = []
})

describe('lo que espera por la persona (AUD-105)', () => {
  it('la líder ve cuántas hay por atender y la cifra abre esa lista', async () => {
    api.get.mockResolvedValue({ count: 1234, results: [] })
    abrir(['solicitud.revisar'])
    const cifra = await screen.findByRole('link', { name: '1.234 Solicitudes por atender' })
    expect(cifra).toHaveAttribute('href', '/panel-solicitudes')
    expect(api.get).toHaveBeenCalledTimes(1)
  })

  it('el operativo ve devueltas, borradores y pendientes de enviar, cada una con su lista filtrada', async () => {
    api.get.mockImplementation(async (ruta) => ({ count: ruta.includes('DEVUELTA') ? 2 : 3 }))
    app.cola = [{ id: 'a' }]
    abrir(['solicitud.crear'])
    expect(await screen.findByRole('link', { name: '2 Devueltas para corregir' })).toHaveAttribute(
      'href',
      '/solicitudes?estado=DEVUELTA',
    )
    expect(screen.getByRole('link', { name: '3 Borradores' })).toHaveAttribute(
      'href',
      '/solicitudes?estado=EN_ELABORACION',
    )
    expect(screen.getByRole('link', { name: '1 Pendientes de enviar' })).toHaveAttribute('href', '/pendientes')
  })

  it('sin señal cuenta la copia del celular y lo dice', async () => {
    const f = (id, estado) => ({ id, estado, version: 1, creada_en: '2030-01-01' })
    await guardarEnLista(5, [f('a', 'DEVUELTA'), f('b', 'DEVUELTA'), f('c', 'CANCELADA')], await marcaSesion())
    api.get.mockRejectedValue(new ApiError('Sin conexión', 0))
    abrir(['solicitud.crear'])
    expect(await screen.findByRole('link', { name: '2 Devueltas para corregir' })).toBeInTheDocument()
    expect(screen.getByText(/se cuenta lo descargado en este celular/)).toBeInTheDocument()
  })

  it('se actualiza con los avisos y no sale en los perfiles que no esperan nada', async () => {
    api.get.mockResolvedValue({ count: 1 })
    const { unmount } = abrir(['solicitud.revisar'])
    await screen.findByRole('link', { name: '1 Solicitudes por atender' })
    api.get.mockResolvedValue({ count: 2 })
    window.dispatchEvent(new CustomEvent('ilux:aviso', { detail: { tipo: 'solicitud.enviada', id: 'x' } }))
    await waitFor(() => expect(screen.getByRole('link', { name: '2 Solicitudes por atender' })).toBeInTheDocument())
    unmount()
    const { container } = abrir(['configuracion.gestionar'])
    expect(container).toBeEmptyDOMElement()
  })
})
