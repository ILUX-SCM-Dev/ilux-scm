import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

// Panel de usuarios: cédula opcional y eliminar solo a quien nunca usó la app (ajustes del 18 dic). Datos sintéticos
const avisar = vi.fn()
vi.mock('../contexto.jsx', () => ({ useApp: () => ({ user: { id: 1, perfil: 'ADMIN' }, avisar }) }))

const lista = [
  {
    id: 1,
    username: 'adm',
    first_name: 'Admin',
    last_name: '',
    perfil: 'ADMIN',
    perfil_nombre: 'Administrador',
    activo: true,
    cedula: '',
    eliminable: false,
  },
  {
    id: 5,
    username: 'ana.p',
    first_name: 'Ana',
    last_name: 'P',
    perfil: 'OPERATIVO',
    perfil_nombre: 'Operativo',
    activo: true,
    cedula: '1000000123',
    eliminable: true,
  },
  {
    id: 6,
    username: 'luis.r',
    first_name: 'Luis',
    last_name: 'R',
    perfil: 'ALMACEN',
    perfil_nombre: 'Almacén',
    activo: true,
    cedula: '',
    eliminable: false,
  },
]
const api = {
  get: vi.fn(() => Promise.resolve(lista)),
  post: vi.fn(() => Promise.resolve({ username: 'eva.m', clave_temporal: 'abcd-efgh-jkmn' })),
  patch: vi.fn(() => Promise.resolve({})),
  del: vi.fn(() => Promise.resolve(null)),
}
vi.mock('../api.js', () => ({ api }))
const { default: Usuarios } = await import('./Usuarios.jsx')

beforeEach(() => vi.clearAllMocks())

describe('Usuarios (ajustes 18 dic)', () => {
  it('crea con cédula (solo números) y la muestra en la lista', async () => {
    render(<Usuarios />)
    expect(await screen.findByText('1000000123')).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText(/^Nombre/), 'Eva')
    await userEvent.type(screen.getByLabelText(/Usuario para entrar/), 'eva.m')
    await userEvent.type(screen.getAllByLabelText(/^Cédula/)[0], '1.000.000.999')
    await userEvent.click(screen.getByRole('button', { name: /Crear usuario/ }))
    expect(api.post).toHaveBeenCalledWith(
      '/usuarios/',
      expect.objectContaining({ username: 'eva.m', cedula: '1000000999' }),
    )
  })

  it('Eliminar solo aparece para quien nunca usó la app y pide confirmar', async () => {
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    render(<Usuarios />)
    const fila = (await screen.findByText('ana.p')).closest('tr')
    expect(within(screen.getByText('luis.r').closest('tr')).queryByRole('button', { name: 'Eliminar' })).toBeNull()
    await userEvent.click(within(fila).getByRole('button', { name: 'Eliminar' }))
    expect(api.del).toHaveBeenCalledWith('/usuarios/5/')
    await waitFor(() => expect(avisar).toHaveBeenCalledWith('Usuario eliminado.'))
  })

  it('editar manda la cédula', async () => {
    render(<Usuarios />)
    const fila = (await screen.findByText('luis.r')).closest('tr')
    await userEvent.click(within(fila).getByRole('button', { name: 'Editar' }))
    const form = screen.getByRole('form', { name: 'Editar luis.r' })
    await userEvent.type(within(form).getByLabelText(/^Cédula/), '1000000555')
    await userEvent.click(within(form).getByRole('button', { name: 'Guardar' }))
    expect(api.patch).toHaveBeenCalledWith('/usuarios/6/', expect.objectContaining({ cedula: '1000000555' }))
  })
})
