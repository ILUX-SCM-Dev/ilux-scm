import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes, useParams } from 'react-router-dom'
import { expect, it, vi } from 'vitest'
import { porQueNoEsRemision, tokenDe } from '../recepcion/qr.js'

vi.mock('../contexto.jsx', () => ({ useApp: () => ({ maestros: { remisiones: [] } }) }))
const { default: Recibir } = await import('./Recibir.jsx')

const TOKEN = '7b1c2f3a-1111-4222-8333-444455556666:firma-de_prueba'
const Abierta = () => <p>Abrió {useParams().token}</p>
const montar = () =>
  render(
    <MemoryRouter initialEntries={['/recibir']}>
      <Routes>
        <Route path="/recibir" element={<Recibir />} />
        <Route path="/r/:token" element={<Abierta />} />
      </Routes>
    </MemoryRouter>,
  )

it('AUD-115: dice en qué hoja y en qué parte está el código QR', () => {
  montar()
  expect(screen.getByText(/que trae el conductor/)).toHaveTextContent(
    'Escanea el código QR de la hoja de la remisión que trae el conductor. Está al final, abajo a la derecha. La hoja de la solicitud no tiene código QR.',
  )
})

it('AUD-115: si no es una remisión, dice qué documento buscar y no pierde lo escrito', async () => {
  montar()
  const campo = screen.getByLabelText(/Pega aquí el enlace del código QR/)
  await userEvent.type(campo, 'SOL-2030-0007')
  await userEvent.click(screen.getByRole('button', { name: 'Abrir la remisión' }))
  expect(screen.getByRole('alert')).toHaveTextContent('Eso es de la solicitud, no de la remisión. Busca la hoja')
  expect(campo).toHaveValue('SOL-2030-0007')
  await userEvent.clear(campo)
  expect(screen.queryByRole('alert')).toBeNull()
  await userEvent.click(campo)
  await userEvent.paste(`https://scm.ejemplo.co/r/${TOKEN}`)
  await userEvent.click(screen.getByRole('button', { name: 'Abrir la remisión' }))
  expect(await screen.findByText(`Abrió ${TOKEN}`)).toBeInTheDocument()
})

it('reconoce la forma del código sin adivinar', () => {
  expect(porQueNoEsRemision(TOKEN)).toBe('')
  expect(porQueNoEsRemision(`https://scm.ejemplo.co/r/${encodeURIComponent(TOKEN)}`)).toBe('')
  expect(porQueNoEsRemision('9001')).toMatch(/^Con el número no se puede abrir/)
  expect(porQueNoEsRemision('https://scm.ejemplo.co/solicitudes/7b1c')).toMatch(/^Eso es de la solicitud/)
  expect(porQueNoEsRemision('7701234567890')).toMatch(/^Ese código no es de una remisión/)
  expect(tokenDe('100%')).toBe('100%') // un «%» suelto tumbaba la pantalla
})
