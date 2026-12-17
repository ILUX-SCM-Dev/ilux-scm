import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api.js'
import { borrarTodo, leerDato } from '../sinconexion/almacen.js'

const app = { user: { id: 5 }, online: true, maestros: { catalogo: [] }, cola: [], avisar: vi.fn(), version: 0 }
vi.mock('../contexto.jsx', () => ({ useApp: () => app }))
const fila = (n, estado = 'DEVUELTA') => ({
  id: `u${n}`,
  numero_mostrado: `SOL-2030-000${n}`,
  proyecto_nombre: 'Obra',
  estado,
  estado_nombre: estado,
  creada_en: '2030-01-01T10:00:00Z',
})
const { api } = vi.hoisted(() => ({ api: { get: vi.fn() } }))
vi.mock('../api.js', async (orig) => ({ ...(await orig()), api }))
const { default: MisSolicitudes } = await import('./MisSolicitudes.jsx')

const montar = () =>
  render(
    <MemoryRouter initialEntries={['/solicitudes']}>
      <Routes>
        <Route path="/solicitudes" element={<MisSolicitudes />} />
        <Route path="/solicitudes/:id" element={<p>DETALLE</p>} />
      </Routes>
    </MemoryRouter>,
  )

describe('Mis solicitudes (#32)', () => {
  beforeEach(async () => {
    await borrarTodo()
    vi.clearAllMocks()
    app.cola = []
  })

  it('lista, guarda el detalle de las corregibles para sin señal y abre el detalle', async () => {
    api.get.mockImplementation((ruta) =>
      Promise.resolve(
        ruta.startsWith('/solicitudes/?')
          ? { results: [fila(1), fila(2, 'EN_REVISION')], next: null }
          : { id: ruta.split('/')[2], estado: 'DEVUELTA' },
      ),
    )
    montar()
    expect(await screen.findByText('SOL-2030-0001')).toBeInTheDocument()
    await waitFor(async () => expect(await leerDato('solicitud_5_u1')).toMatchObject({ id: 'u1' }))
    expect(await leerDato('solicitud_5_u2')).toBeNull() // en revisión no se puede corregir: no se descarga
    await userEvent.click(screen.getByRole('button', { name: 'Ver y corregir' }))
    expect(await screen.findByText('DETALLE')).toBeInTheDocument()
  })

  it('busca por número en el servidor', async () => {
    api.get.mockResolvedValue({ results: [fila(1)], next: null })
    montar()
    await screen.findByText('SOL-2030-0001')
    await userEvent.type(screen.getByLabelText('Buscar por número'), '0001')
    await waitFor(() => expect(api.get).toHaveBeenCalledWith('/solicitudes/?mias=1&numero=0001'))
  })

  it('sin señal: última lista descargada, búsqueda local y lo que espera en la cola', async () => {
    api.get.mockResolvedValueOnce({ results: [fila(1), fila(2)], next: null })
    const { unmount } = montar()
    await screen.findByText('SOL-2030-0002')
    unmount()
    api.get.mockRejectedValue(new ApiError('Sin conexión', 0))
    app.cola = [{ id: 'a', tipo: 'solicitud.enviar', resumen: 'Solicitud X · enviar a revisión', estado: 'pendiente' }]
    montar()
    expect(await screen.findByText(/última lista descargada/)).toBeInTheDocument()
    expect(screen.getByText(/enviar a revisión · Pendiente/)).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText('Buscar por número'), '0002')
    await waitFor(() => expect(screen.queryByText('SOL-2030-0001')).toBeNull())
    expect(screen.getByText('SOL-2030-0002')).toBeInTheDocument()
  })

  it('ver más trae la página siguiente', async () => {
    api.get
      .mockResolvedValueOnce({ results: [fila(1)], next: 'http://x/api/solicitudes/?mias=1&page=2' })
      .mockResolvedValue({ results: [fila(2)], next: null })
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Ver más' }))
    expect(await screen.findByText('SOL-2030-0002')).toBeInTheDocument()
    expect(api.get).toHaveBeenCalledWith('/solicitudes/?mias=1&page=2')
  })
})
