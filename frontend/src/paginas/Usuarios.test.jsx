import { cleanup, render, screen, waitFor, within } from '@testing-library/react'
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

const confirmar = (boton) => userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: boton }))

describe('AUD-132: la clave temporal sale al frente', () => {
  const enFila = (u, boton) => within(screen.getByText(u).closest('tr')).getByRole('button', { name: boton })

  it('restablecer pregunta con el nombre; cancelar no cambia nada y el cursor vuelve al botón', async () => {
    render(<Usuarios />)
    await screen.findByText('ana.p')
    await userEvent.click(enFila('ana.p', 'Restablecer clave'))
    const d = screen.getByRole('dialog', { name: '¿Darle una clave nueva a Ana P?' })
    expect(d).toHaveTextContent('su sesión se cierra')
    expect(within(d).getByRole('button', { name: 'Cancelar' })).toHaveFocus()
    await confirmar('Cancelar')
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(api.post).not.toHaveBeenCalled()
    expect(enFila('ana.p', 'Restablecer clave')).toHaveFocus()
  })

  it('al confirmar muestra nombre, usuario y clave; solo se cierra con «Ya la anoté» y vuelve a la fila', async () => {
    render(<Usuarios />)
    await screen.findByText('ana.p')
    await userEvent.click(enFila('ana.p', 'Restablecer clave'))
    await confirmar('Restablecer clave')
    const d = await screen.findByRole('dialog', { name: 'Clave temporal de Ana P' })
    expect(api.post).toHaveBeenCalledWith('/usuarios/5/restablecer-clave/')
    expect(d).toHaveTextContent('ana.p')
    expect(within(d).getByText('abcd-efgh-jkmn')).toBeInTheDocument()
    await userEvent.keyboard('{Escape}')
    expect(screen.getByText('abcd-efgh-jkmn')).toBeInTheDocument()
    await confirmar('Ya la anoté')
    expect(screen.queryByText('abcd-efgh-jkmn')).toBeNull()
    expect(enFila('ana.p', 'Editar')).toHaveFocus()
  })

  it('al crear, igual: la clave al frente y después la fila del usuario nuevo', async () => {
    const eva = { ...lista[1], id: 9, username: 'eva.m', first_name: 'Eva', last_name: '' }
    api.post.mockResolvedValueOnce({ ...eva, clave_temporal: 'abcd-efgh-jkmn' })
    render(<Usuarios />)
    await screen.findByText('ana.p')
    api.get.mockResolvedValueOnce([...lista, eva])
    await userEvent.type(screen.getByLabelText(/^Nombre/), 'Eva')
    await userEvent.type(screen.getByLabelText(/Usuario para entrar/), 'eva.m')
    await userEvent.click(screen.getByRole('button', { name: /Crear usuario/ }))
    expect(await screen.findByRole('dialog', { name: 'Clave temporal de Eva' })).toHaveTextContent('abcd-efgh-jkmn')
    await confirmar('Ya la anoté')
    expect(enFila('eva.m', 'Editar')).toHaveFocus()
  })

  it('«Copiar» dice si se copió; si el celular no deja, que la anote', async () => {
    const usuario = userEvent.setup()
    render(<Usuarios />)
    await screen.findByText('ana.p')
    await usuario.click(enFila('ana.p', 'Restablecer clave'))
    await usuario.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Restablecer clave' }))
    await usuario.click(await screen.findByRole('button', { name: 'Copiar' }))
    expect(await screen.findByText('Copiada.')).toBeInTheDocument()
    vi.spyOn(navigator.clipboard, 'writeText').mockRejectedValueOnce(new Error('no'))
    await usuario.click(screen.getByRole('button', { name: 'Copiar' }))
    expect(await screen.findByText('No se pudo copiar. Anótala en un papel.')).toBeInTheDocument()
  })

  it('desactivar pregunta; activar no', async () => {
    render(<Usuarios />)
    await screen.findByText('ana.p')
    await userEvent.click(enFila('ana.p', 'Desactivar'))
    expect(screen.getByRole('dialog', { name: '¿Desactivar a Ana P?' })).toHaveTextContent('Ya no podrá entrar')
    await userEvent.keyboard('{Escape}')
    expect(api.post).not.toHaveBeenCalled()
    await userEvent.click(enFila('ana.p', 'Desactivar'))
    await confirmar('Desactivar')
    expect(api.post).toHaveBeenCalledWith('/usuarios/5/desactivar/')
  })

  it('la ayuda de la cédula ya no habla de receptores (D31)', async () => {
    render(<Usuarios />)
    expect(await screen.findByLabelText(/^Cédula/)).toHaveAccessibleDescription(
      'Opcional. Solo la ve quien gestiona usuarios. Si no la necesitan, déjala vacía.',
    )
  })
})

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
    const form = screen.getByRole('form', { name: 'Editar usuario: Luis R' })
    await userEvent.type(within(form).getByLabelText(/^Cédula/), '1000000555')
    await userEvent.click(within(form).getByRole('button', { name: 'Guardar' }))
    expect(api.patch).toHaveBeenCalledWith('/usuarios/6/', expect.objectContaining({ cedula: '1000000555' }))
  })
})

describe('Editar debajo de la fila (AUD-123)', () => {
  const filaDe = async (u) => (await screen.findByText(u)).closest('tr')
  const editar = async (u) => userEvent.click(within(await filaDe(u)).getByRole('button', { name: 'Editar' }))
  const form = (n) => screen.getByRole('form', { name: `Editar usuario: ${n}` })

  it('se abre bajo la fila que se tocó, resaltada y con el cursor en el primer campo', async () => {
    render(<Usuarios />)
    await editar('ana.p')
    const fila = await filaDe('ana.p')
    expect(fila.nextElementSibling).toContainElement(form('Ana P'))
    expect(fila).toHaveClass('fila-activa')
    expect(within(form('Ana P')).getByLabelText(/^Nombre/)).toHaveFocus()
    expect(within(fila).getByRole('button', { name: 'Editar' })).toHaveAttribute('aria-expanded', 'true')
  })

  it('Enter guarda, se cierra y el cursor vuelve al «Editar» de esa fila', async () => {
    render(<Usuarios />)
    await editar('luis.r')
    await userEvent.type(within(form('Luis R')).getByLabelText(/^Apellidos/), 'uiz{Enter}')
    expect(api.patch).toHaveBeenCalledWith('/usuarios/6/', {
      first_name: 'Luis',
      last_name: 'Ruiz',
      perfil: 'ALMACEN',
      cedula: '',
    })
    await waitFor(() => expect(screen.queryByRole('form', { name: /Editar usuario/ })).toBeNull())
    expect(within(await filaDe('luis.r')).getByRole('button', { name: 'Editar' })).toHaveFocus()
    expect(api.post).not.toHaveBeenCalled()
  })

  it('si no se puede guardar, lo dice en el formulario y no se pierde lo escrito', async () => {
    api.patch.mockRejectedValueOnce(new Error('Esa cédula ya la tiene otra persona.'))
    render(<Usuarios />)
    await editar('luis.r')
    await userEvent.type(within(form('Luis R')).getByLabelText(/^Cédula/), '1000000123{Enter}')
    expect(await within(form('Luis R')).findByRole('alert')).toHaveTextContent('Esa cédula ya la tiene otra persona.')
    expect(within(form('Luis R')).getByLabelText(/^Cédula/)).toHaveValue('1000000123')
  })
})

describe('El error de crear se quita cuando ya no aplica (AUD-124)', () => {
  const repetido = 'Ese usuario ya existe.'
  async function fallar() {
    api.post.mockRejectedValueOnce(new Error(repetido))
    render(<Usuarios />)
    await screen.findByText('ana.p')
    await userEvent.type(screen.getByLabelText(/^Nombre/), 'Ana')
    await userEvent.type(screen.getByLabelText(/Usuario para entrar/), 'ana.p')
    await userEvent.click(screen.getByRole('button', { name: /Crear usuario/ }))
    expect(await screen.findByRole('alert')).toHaveTextContent(repetido)
  }
  const enFila = (u, boton) => within(screen.getByText(u).closest('tr')).getByRole('button', { name: boton })

  it('al corregir el campo', async () => {
    await fallar()
    await userEvent.type(screen.getByLabelText(/Usuario para entrar/), '2')
    expect(screen.queryByText(repetido)).toBeNull()
  })

  it('al completar otra acción: desactivar, eliminar o editar', async () => {
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    for (const [boton, dice] of [
      ['Desactivar', 'Usuario desactivado: su sesión se cerró.'],
      ['Eliminar', 'Usuario eliminado.'],
      ['Editar', 'Usuario actualizado.'],
    ]) {
      await fallar()
      await userEvent.click(enFila('ana.p', boton))
      if (boton === 'Desactivar') await confirmar(boton) // ahora pregunta antes (AUD-132)
      if (boton === 'Editar') await userEvent.click(screen.getByRole('button', { name: 'Guardar' }))
      await waitFor(() => expect(avisar).toHaveBeenCalledWith(dice))
      await waitFor(() => expect(screen.queryByText(repetido)).toBeNull())
      cleanup()
    }
  })

  it('si la otra acción falla, el error sigue', async () => {
    await fallar()
    api.post.mockRejectedValueOnce(new Error('Es el único administrador activo.'))
    await userEvent.click(enFila('ana.p', 'Desactivar'))
    await confirmar('Desactivar')
    await waitFor(() => expect(avisar).toHaveBeenCalledWith('Es el único administrador activo.', 'error'))
    expect(screen.getByText(repetido)).toBeInTheDocument()
  })
})
