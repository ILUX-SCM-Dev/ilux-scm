import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api.js'

const app = {
  user: { nombre: 'Ana Prueba' },
  empresa: { nombre: 'Empresa de Ejemplo' },
  login: vi.fn(),
  salir: vi.fn(),
  avisar: vi.fn(),
  actualizarUsuario: vi.fn(),
}
vi.mock('../contexto.jsx', () => ({ useApp: () => app }))
vi.mock('../api.js', async (original) => ({ ...(await original()), api: { post: vi.fn() } }))
const { api } = await import('../api.js')
const { default: CambiarClave } = await import('./CambiarClave.jsx')
const { default: Login } = await import('./Login.jsx')

const montar = (hijo) =>
  render(
    <MemoryRouter initialEntries={['/mi-clave']}>
      <Routes>
        <Route path="/mi-clave" element={hijo} />
        <Route path="/" element={<p>INICIO</p>} />
      </Routes>
    </MemoryRouter>,
  )
const escribir = async (campo, texto) => {
  await userEvent.click(screen.getByLabelText(campo))
  await userEvent.paste(texto)
}
const requisitos = () => screen.getAllByRole('listitem').map((l) => l.textContent.split(' · ')[1])
const guardar = () => userEvent.click(screen.getByRole('button', { name: /^Guardar/ }))

beforeEach(() => vi.clearAllMocks())

describe('Contraseña (AUD-117)', () => {
  it('con clave temporal: como el ingreso, con logo, saludo y sin menú', () => {
    montar(<CambiarClave obligatorio />)
    expect(screen.getByRole('heading', { name: 'Hola, Ana Prueba' })).toBeInTheDocument()
    expect(screen.getByText('Empresa de Ejemplo')).toBeInTheDocument()
    expect(document.querySelector('.acceso .acceso-caja')).toBeInTheDocument()
    expect(screen.queryByRole('navigation')).toBeNull()
    expect(screen.queryByRole('button', { name: /Volver/ })).toBeNull()
  })

  it('los requisitos se marcan solos, con texto y no solo con color', async () => {
    montar(<CambiarClave obligatorio />)
    expect(requisitos()).toEqual(['Falta', 'Falta', 'Falta'])
    await escribir('Contraseña nueva', '12345')
    expect(screen.getByText(/llevas 5/)).toBeInTheDocument()
    await escribir('Contraseña nueva', 'ana.prueba')
    expect(requisitos()).toEqual(['Listo', 'Listo', 'Falta'])
    await escribir('Escríbela otra vez', '12345ana.prueba')
    expect(requisitos()).toEqual(['Listo', 'Listo', 'Listo'])
  })

  it('cada error sale en su campo, con el cursor ahí, y no llama al servidor', async () => {
    montar(<CambiarClave obligatorio />)
    await escribir('Clave temporal', 'temporal-1')
    await escribir('Contraseña nueva', '1234567890')
    await guardar()
    expect(screen.getByLabelText('Contraseña nueva')).toHaveAccessibleDescription(
      /Tiene solo números\. Agrégale letras/,
    )
    expect(screen.getByLabelText('Escríbela otra vez')).toHaveAccessibleDescription(/Escríbela otra vez/)
    expect(screen.getByLabelText('Contraseña nueva')).toHaveFocus()
    expect(api.post).not.toHaveBeenCalled()
  })

  it('lo que rechaza el servidor va junto al campo y no se pierde lo escrito', async () => {
    const dice = 'La contraseña no puede ser solo tu nombre o tu usuario.'
    api.post.mockRejectedValue(new ApiError(dice, 400, 'validacion', { nueva: [dice] }))
    montar(<CambiarClave obligatorio />)
    await escribir('Clave temporal', 'temporal-1')
    await escribir('Contraseña nueva', 'ana.prueba')
    await escribir('Escríbela otra vez', 'ana.prueba')
    await guardar()
    await waitFor(() =>
      expect(screen.getByLabelText('Contraseña nueva')).toHaveAccessibleDescription(/solo tu nombre o/),
    )
    expect(screen.getByLabelText('Contraseña nueva')).toBeInvalid()
    expect(screen.getByLabelText('Escríbela otra vez')).toHaveValue('ana.prueba')
  })

  it('al terminar avisa y entra a la app', async () => {
    api.post.mockResolvedValue({ user: { nombre: 'Ana Prueba', debe_cambiar_clave: false } })
    montar(<CambiarClave obligatorio />)
    await escribir('Clave temporal', 'temporal-1')
    await escribir('Contraseña nueva', 'ana.prueba2027')
    await escribir('Escríbela otra vez', 'ana.prueba2027')
    await guardar()
    expect(await screen.findByText('INICIO')).toBeInTheDocument()
    expect(api.post).toHaveBeenCalledWith('/auth/cambiar-clave/', { actual: 'temporal-1', nueva: 'ana.prueba2027' })
    expect(app.avisar).toHaveBeenCalledWith(expect.stringContaining('tu contraseña quedó guardada'))
  })

  it('la voluntaria usa los mismos campos y se puede volver', async () => {
    montar(<CambiarClave />)
    // AUD-141: con la misma tarjeta centrada del primer ingreso
    expect(screen.getByRole('heading', { name: 'Cambiar mi contraseña' }).closest('.acceso-caja')).not.toBeNull()
    expect(screen.getAllByRole('button', { name: /^Mostrar/ })).toHaveLength(3)
    await userEvent.click(screen.getByRole('button', { name: 'Volver' }))
    expect(screen.getByText('INICIO')).toBeInTheDocument()
  })

  it('en el ingreso también se puede ver la contraseña', async () => {
    montar(<Login />)
    const campo = screen.getByLabelText('Contraseña')
    await escribir('Contraseña', 'secreta')
    expect(campo).toHaveAttribute('type', 'password')
    await userEvent.click(screen.getByRole('button', { name: /^Mostrar/ }))
    expect(campo).toHaveAttribute('type', 'text')
    expect(campo).toHaveValue('secreta')
    await userEvent.click(screen.getByRole('button', { name: /^Ocultar/ }))
    expect(campo).toHaveAttribute('type', 'password')
  })
})
