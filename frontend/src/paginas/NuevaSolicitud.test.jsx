import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { borrarTodo } from '../sinconexion/almacen.js'
import { leerEnCurso } from '../solicitudes/formulario.js'

// Sin señal: se llena con la copia local de proyectos y lo escrito no se pierde al cerrar la pantalla (#28, D11)
vi.mock('../contexto.jsx', () => ({
  useApp: () => ({
    user: { id: 5, nombre: 'Oscar' },
    online: false,
    maestros: { proyectos: [{ id: 7, nombre: 'Obra', codigo: '', cliente: 1, cliente_nombre: 'Cliente Demo' }] },
  }),
}))
const { default: NuevaSolicitud } = await import('./NuevaSolicitud.jsx')

describe('Nueva solicitud', () => {
  beforeEach(() => borrarTodo())

  it('guarda lo escrito en el celular y lo retoma al volver', async () => {
    const { unmount } = render(<NuevaSolicitud />)
    await userEvent.type(await screen.findByLabelText('Observaciones'), 'Llevar escalera')
    await waitFor(async () => expect((await leerEnCurso(5))?.observaciones).toBe('Llevar escalera'))
    const id = (await leerEnCurso(5)).id
    unmount()
    render(<NuevaSolicitud />)
    expect(await screen.findByLabelText('Observaciones')).toHaveValue('Llevar escalera')
    expect(screen.getByText(new RegExp(`Provisional · ${id.slice(0, 6)}`))).toBeInTheDocument()
  })
})
