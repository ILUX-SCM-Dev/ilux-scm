import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

// AUD-08: una cadena detenida se ve con su causa y se recupera en el formulario (nada se pierde en silencio)
const app = {
  cola: [
    {
      id: 'a1',
      entidad: 'solicitud:S',
      tipo: 'solicitud.crear',
      resumen: 'Solicitud Provisional S · guardar borrador',
      creada: '2030-01-01T10:00:00Z',
      estado: 'rechazada',
      error: 'Ese proyecto está archivado',
    },
    {
      id: 'a2',
      entidad: 'solicitud:S',
      tipo: 'solicitud.enviar',
      resumen: 'Solicitud Provisional S · enviar a revisión',
      creada: '2030-01-01T10:01:00Z',
      estado: 'bloqueada',
      error: 'antes se rechazó…',
    },
  ],
  colaAjena: 0,
  online: true,
  enviarCola: vi.fn(),
  descartarCola: vi.fn(),
  recuperarCadena: vi.fn(async () => 'Recuperada.'),
  avisar: vi.fn(),
}
vi.mock('../contexto.jsx', () => ({ useApp: () => app }))
const { default: Pendientes } = await import('./Pendientes.jsx')

describe('Pendientes: cadenas detenidas', () => {
  it('muestra rechazada y detenida con su causa, y un solo botón para recuperar la solicitud', async () => {
    render(
      <MemoryRouter>
        <Routes>
          <Route path="/" element={<Pendientes />} />
          <Route path="/solicitudes/nueva" element={<p>FORMULARIO</p>} />
        </Routes>
      </MemoryRouter>,
    )
    expect(screen.getByText('No se pudo guardar')).toBeInTheDocument()
    expect(screen.getByText('Detenida: depende de otra que no se pudo guardar')).toBeInTheDocument()
    const botones = screen.getAllByRole('button', { name: 'Recuperar en el formulario' })
    expect(botones).toHaveLength(1)
    await userEvent.click(botones[0])
    expect(app.recuperarCadena).toHaveBeenCalledWith('solicitud:S')
    expect(await screen.findByText('FORMULARIO')).toBeInTheDocument()
  })

  it('AUD-143: al quitar una recepción dice que hay que volver a recibirla, no que use un botón que ahí no existe', async () => {
    const antes = app.cola
    app.cola = [{ ...antes[0], id: 'r1', entidad: 'remision:R', tipo: 'recepcion.crear', resumen: 'Recibir 0004' }]
    const confirmar = vi.spyOn(window, 'confirm').mockReturnValue(false)
    render(<Pendientes />, { wrapper: MemoryRouter })
    expect(screen.queryByRole('button', { name: 'Recuperar en el formulario' })).toBeNull()
    await userEvent.click(screen.getByRole('button', { name: 'Quitar' }))
    expect(confirmar).toHaveBeenCalledWith(expect.stringContaining('tienes que volver a recibirla'))
    expect(confirmar).not.toHaveBeenCalledWith(expect.stringContaining('Recuperar en el formulario'))
    app.cola = antes
    confirmar.mockRestore()
  })

  it('AUD-135: un envío que el servidor no logra guardar dice que no se pierde y a quién avisar', () => {
    const c = { id: 'b1', entidad: 'solicitud:T', resumen: 'Solicitud T', creada: '2030-01-01T10:00:00Z' }
    app.cola = [
      { ...c, estado: 'pendiente', intentos: 3, fallos500: 3, error: 'Error del servidor' },
      { ...c, id: 'b2', entidad: 'solicitud:U', estado: 'pendiente', intentos: 3, fallos500: 0, error: 'Sin señal' },
    ]
    render(<Pendientes />, { wrapper: MemoryRouter })
    expect(screen.getByText('No se ha podido enviar · 3 intentos')).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent(/No se pierde.*Avísale al administrador/)
    expect(screen.getByText('Pendiente · 3 intentos')).toBeInTheDocument() // sin señal: como siempre
  })
})
