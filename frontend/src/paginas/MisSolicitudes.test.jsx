import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api.js'
import { borrarTodo } from '../sinconexion/almacen.js'
import { leerEnCurso } from '../solicitudes/formulario.js'

const app = {
  user: { id: 5 },
  online: true,
  maestros: { catalogo: [] },
  cola: [],
  avisar: vi.fn(),
  version: 0,
}
vi.mock('../contexto.jsx', () => ({ useApp: () => app }))
const fila = {
  id: 'u1',
  numero_mostrado: 'SOL-2030-0001',
  proyecto_nombre: 'Obra',
  estado: 'DEVUELTA',
  estado_nombre: 'Devuelta para corrección',
  creada_en: '2030-01-01T10:00:00Z',
}
const { api } = vi.hoisted(() => ({ api: { get: vi.fn() } }))
vi.mock('../api.js', async (orig) => ({ ...(await orig()), api }))
const { default: MisSolicitudes } = await import('./MisSolicitudes.jsx')

const montar = () =>
  render(
    <MemoryRouter initialEntries={['/solicitudes']}>
      <Routes>
        <Route path="/solicitudes" element={<MisSolicitudes />} />
        <Route path="/solicitudes/nueva" element={<p>FORMULARIO</p>} />
      </Routes>
    </MemoryRouter>,
  )

describe('Mis solicitudes (#31)', () => {
  beforeEach(async () => {
    await borrarTodo()
    vi.clearAllMocks()
    app.cola = []
  })

  it('lista las del servidor y abre una devuelta para corregirla', async () => {
    api.get.mockImplementation((ruta) =>
      Promise.resolve(
        ruta.includes('mias') ? { results: [fila] } : { ...fila, version: 4, elementos: [], actividades: [] },
      ),
    )
    montar()
    expect(await screen.findByText('SOL-2030-0001')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Corregir' }))
    expect(await screen.findByText('FORMULARIO')).toBeInTheDocument()
    expect((await leerEnCurso(5)).version).toBe(4)
  })

  it('sin señal muestra la última lista descargada y lo que espera en la cola', async () => {
    api.get.mockResolvedValueOnce({ results: [fila] })
    const { unmount } = montar()
    await screen.findByText('SOL-2030-0001')
    unmount()
    api.get.mockRejectedValue(new ApiError('Sin conexión', 0))
    app.cola = [
      {
        id: 'a',
        tipo: 'solicitud.enviar',
        resumen: 'Solicitud Provisional abc · enviar a revisión',
        estado: 'pendiente',
      },
    ]
    montar()
    expect(await screen.findByText(/última lista descargada/)).toBeInTheDocument()
    expect(screen.getByText('SOL-2030-0001')).toBeInTheDocument()
    expect(screen.getByText(/enviar a revisión · Pendiente/)).toBeInTheDocument()
  })
})
