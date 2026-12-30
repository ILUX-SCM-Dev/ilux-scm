import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it, vi } from 'vitest'

const app = { login: vi.fn(), empresa: null }
vi.mock('../contexto.jsx', () => ({ useApp: () => app }))
const { default: Login } = await import('./Login.jsx')

it('AUD-131: dice a quién pedirle ayuda si se olvidó la contraseña y muestra el aviso del bloqueo', async () => {
  const bloqueo = 'Demasiados intentos. Espera 15 minutos o pídele a la líder de servicios una clave nueva.'
  app.login.mockRejectedValueOnce(new Error(bloqueo))
  render(<Login />)
  expect(
    screen.getByText('¿Olvidaste tu contraseña? Pídele una clave nueva a la líder de servicios o al administrador.'),
  ).toBeInTheDocument()
  await userEvent.type(screen.getByLabelText('Usuario'), 'operativo')
  await userEvent.type(screen.getByLabelText('Contraseña'), 'mala')
  await userEvent.click(screen.getByRole('button', { name: 'Ingresar' }))
  expect(await screen.findByRole('alert')).toHaveTextContent(bloqueo)
})
