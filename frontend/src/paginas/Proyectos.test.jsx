import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

// Panel de proyectos y clientes (#65). La API y el contexto se reemplazan por unos de prueba.
const avisar = vi.fn()
const cargarMaestros = vi.fn()
vi.mock('../contexto.jsx', () => ({ useApp: () => ({ avisar, cargarMaestros }) }))

const clientes = [
  { id: 1, nombre: 'Cliente Uno', nit: '900', archivado: false, proyectos_activos: 1 },
  { id: 2, nombre: 'Cliente Dos', nit: '', archivado: false, proyectos_activos: 0 },
]
const proyectos = [
  {
    id: 7,
    nombre: 'Obra norte',
    codigo: 'P-1',
    cliente: 1,
    cliente_nombre: 'Cliente Uno',
    archivado: false,
    version: 3,
  },
]
const api = {
  get: vi.fn((ruta) => Promise.resolve(ruta.startsWith('/clientes/') ? clientes : proyectos)),
  post: vi.fn(() => Promise.resolve({})),
  patch: vi.fn(() => Promise.resolve({})),
  del: vi.fn(() => Promise.resolve(null)),
}
vi.mock('../api.js', () => ({ api }))

const { default: Proyectos } = await import('./Proyectos.jsx')

describe('Proyectos y clientes', () => {
  beforeEach(() => vi.clearAllMocks())

  it('el número del proyecto no se parte en los guiones (AUD-111)', async () => {
    render(<Proyectos />)
    expect(await screen.findByText('P-1')).toHaveClass('sin-corte')
  })

  it('lista proyectos con su cliente y crea uno eligiendo el cliente de la lista', async () => {
    render(<Proyectos />)
    expect(await screen.findByText('Obra norte')).toBeInTheDocument()
    const crear = screen.getByRole('button', { name: /Crear proyecto/ })
    await userEvent.type(screen.getByLabelText(/Nombre del proyecto/), 'Obra sur')
    expect(crear).toBeDisabled() // falta el cliente
    await userEvent.type(screen.getAllByRole('combobox', { name: /Cliente/ })[0], 'dos')
    await userEvent.click(await screen.findByRole('option', { name: /Cliente Dos/ }))
    await userEvent.click(crear)
    await waitFor(() =>
      expect(api.post).toHaveBeenCalledWith('/proyectos/', { nombre: 'Obra sur', codigo: '', cliente: 2 }),
    )
    expect(cargarMaestros).toHaveBeenCalled()
  })

  it('archiva en vez de borrar y no deja archivar un cliente con proyectos activos', async () => {
    render(<Proyectos />)
    await screen.findByText('Obra norte')
    const botones = screen.getAllByRole('button', { name: 'Archivar' })
    await userEvent.click(botones[0])
    expect(api.patch).toHaveBeenCalledWith('/proyectos/7/', { archivado: true, version: 3 })
    expect(botones[1]).toBeDisabled() // Cliente Uno tiene un proyecto activo
    expect(botones[2]).toBeEnabled()
  })

  it('eliminar (18 dic): pide confirmar; un cliente con proyectos no se elimina; si ya se usó, avisa', async () => {
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    render(<Proyectos />)
    await screen.findByText('Obra norte')
    const eliminar = screen.getAllByRole('button', { name: 'Eliminar' })
    expect(eliminar[1]).toBeDisabled() // Cliente Uno tiene un proyecto
    api.del.mockRejectedValueOnce(
      Object.assign(new Error('Este proyecto ya se usó… Archívalo'), { codigo: 'con_historial' }),
    )
    await userEvent.click(eliminar[0])
    expect(api.del).toHaveBeenCalledWith('/proyectos/7/')
    await waitFor(() => expect(avisar).toHaveBeenCalledWith('Este proyecto ya se usó… Archívalo', 'error'))
    await userEvent.click(eliminar[2])
    expect(api.del).toHaveBeenCalledWith('/clientes/2/')
  })
})
