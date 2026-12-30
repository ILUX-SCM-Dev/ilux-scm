import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { describe, expect, it } from 'vitest'
import InfoOperativa from './InfoOperativa.jsx'
import { aPayload, solicitudVacia } from './formulario.js'

function Formulario({ alCambiar = () => {} }) {
  const [form, setForm] = useState(solicitudVacia())
  alCambiar(form)
  return <InfoOperativa form={form} cambiar={(p) => setForm((f) => ({ ...f, ...p }))} />
}

describe('Información operativa (#30)', () => {
  it('enteros, horas con decimales, horario y Sí/No llegan a la API', async () => {
    let ultimo
    render(<Formulario alCambiar={(f) => (ultimo = f)} />)
    await userEvent.type(screen.getByLabelText('Número de técnicos'), '3')
    await userEvent.type(screen.getByLabelText('Número de auxiliares'), '2')
    await userEvent.type(screen.getByLabelText('Cantidad de horas'), '1,5')
    await userEvent.type(screen.getByLabelText('Número de días'), '4')
    await userEvent.click(screen.getByLabelText('Nocturno'))
    const vehiculo = screen.getByRole('group', { name: /vehículo/ })
    await userEvent.click(vehiculo.querySelector('input'))
    expect(aPayload(ultimo)).toMatchObject({
      tecnicos: 3,
      auxiliares: 2,
      horas: '1.5',
      dias: 4,
      horario: 'NOCTURNO',
      vehiculo_empresa: true,
      viaticos: false, // sin responder
    })
  })

  it('técnicos, auxiliares y días no aceptan decimales', async () => {
    let ultimo
    render(<Formulario alCambiar={(f) => (ultimo = f)} />)
    await userEvent.type(screen.getByLabelText('Número de técnicos'), '2,5')
    expect(screen.getByLabelText('Número de técnicos')).toHaveValue('2,5')
    expect(screen.getByLabelText('Número de técnicos')).toHaveAttribute('aria-invalid', 'true')
    expect(ultimo.tecnicos).toBeNull() // AUD-120: antes quedaban 25
  })

  it('no hay campo de valor de viáticos', () => {
    render(<Formulario />)
    expect(screen.queryByLabelText(/valor/i)).toBeNull()
    expect(screen.getByRole('group', { name: /viáticos/ })).toBeInTheDocument()
  })

  it('sin llenar, la API recibe vacíos y No', () => {
    expect(aPayload(solicitudVacia())).toMatchObject({
      tecnicos: null,
      auxiliares: null,
      horas: null,
      dias: null,
      horario: '',
      vehiculo_empresa: false,
      viaticos: false,
    })
  })
})
