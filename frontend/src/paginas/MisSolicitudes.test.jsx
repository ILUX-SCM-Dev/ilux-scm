import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api.js'
import { guardarParaSinSenal } from '../solicitudes/detalle.js'
import { guardarEnLista } from '../solicitudes/lista.js'
import { borrarAlSalir, borrarTodo, guardarSiVigente, leerDato, marcaSesion } from '../sinconexion/almacen.js'

const app = { user: { id: 5 }, online: true, maestros: { catalogo: [] }, cola: [], avisar: vi.fn(), version: 0 }
vi.mock('../contexto.jsx', () => ({ useApp: () => app }))
const fila = (n, estado = 'DEVUELTA') => ({
  id: `u${n}`,
  numero_mostrado: `SOL-2030-000${n}`,
  proyecto_nombre: 'Obra',
  estado,
  estado_nombre: estado,
  creada_en: `2030-01-${String(10 + n).padStart(2, '0')}T10:00:00Z`,
  version: 1,
})
// Responde según la ruta, no por turnos: la pantalla baja en segundo plano el detalle de las corregibles, y el de una
// prueba puede llegar durante la siguiente y gastarse la respuesta de un mockResolvedValueOnce (AUD-83)
const responde = (results, siguiente) => (ruta) => {
  if (!ruta.startsWith('/solicitudes/?')) return Promise.resolve({ id: ruta.split('/')[2], estado: 'DEVUELTA' })
  const hayMas = siguiente && !ruta.includes('page=2')
  return Promise.resolve({
    results: siguiente && !hayMas ? siguiente : results,
    next: hayMas ? 'http://x/api/solicitudes/?mias=1&page=2' : null,
  })
}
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

  it('AUD-141: el buscador tiene su nombre a la vista, no solo el texto gris que se borra al escribir', async () => {
    api.get.mockResolvedValue({ results: [], next: null })
    montar()
    expect(await screen.findByText('Buscar por número')).not.toHaveClass('oculto-visual')
  })

  it('busca por número en el servidor', async () => {
    api.get.mockResolvedValue({ results: [fila(1)], next: null })
    montar()
    await screen.findByText('SOL-2030-0001')
    await userEvent.type(screen.getByLabelText('Buscar por número'), '0001')
    await waitFor(() => expect(api.get).toHaveBeenCalledWith('/solicitudes/?mias=1&numero=0001'))
  })

  it('AUD-143: lo que no se pudo enviar va aparte de lo que espera señal, con su motivo', async () => {
    api.get.mockResolvedValue({ results: [], next: null })
    const accion = (id, estado, error = '') => ({
      id,
      tipo: 'solicitud.enviar',
      resumen: `Solicitud ${id}`,
      estado,
      error,
    })
    app.cola = [accion('A', 'rechazada', 'Obra archivada'), accion('B', 'bloqueada', 'antes…')]
    const { unmount } = montar()
    const caja = await screen.findByRole('region', { name: 'En la cola' })
    expect(caja).toHaveTextContent('No se pudo enviar')
    expect(caja).toHaveTextContent('Solicitud A · No se pudo guardar: Obra archivada')
    expect(caja).toHaveTextContent('Solicitud B · Detenida: antes…')
    expect(caja).not.toHaveTextContent('Esperando señal')
    unmount()
    app.cola = [...app.cola, accion('C', 'pendiente')]
    montar()
    expect(await screen.findByRole('heading', { name: 'Esperando señal' })).toBeInTheDocument()
    expect(screen.getByText('Solicitud C · Pendiente')).toBeInTheDocument()
    app.cola = []
  })

  it('sin señal: última lista descargada, búsqueda local y lo que espera en la cola', async () => {
    api.get.mockImplementation(responde([fila(1), fila(2)]))
    const { unmount } = montar()
    await screen.findByText('SOL-2030-0002')
    unmount()
    api.get.mockRejectedValue(new ApiError('Sin conexión', 0))
    app.cola = [{ id: 'a', tipo: 'solicitud.enviar', resumen: 'Solicitud X · enviar a revisión', estado: 'pendiente' }]
    montar()
    expect(await screen.findByText(/descargado en este celular/)).toBeInTheDocument()
    expect(screen.getByText(/enviar a revisión · Pendiente/)).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText('Buscar por número'), '0002')
    await waitFor(() => expect(screen.queryByText('SOL-2030-0001')).toBeNull())
    expect(screen.getByText('SOL-2030-0002')).toBeInTheDocument()
  })

  it('#170: filtra por estado en el servidor y, sin señal, en la copia del celular', async () => {
    api.get.mockImplementation(responde([fila(1), fila(2, 'CANCELADA'), fila(3, 'EN_REVISION')]))
    const { unmount } = montar()
    await screen.findByText('SOL-2030-0003')
    api.get.mockResolvedValue({ results: [fila(1)], next: null })
    await userEvent.selectOptions(screen.getByLabelText('Estado'), 'Por terminar o corregir')
    // toHaveBeenCalledWith, no «la última»: después la pantalla baja el detalle de las corregibles (sin señal)
    await waitFor(() => expect(api.get).toHaveBeenCalledWith('/solicitudes/?mias=1&estado=EN_ELABORACION%2CDEVUELTA'))
    unmount()
    api.get.mockRejectedValue(new ApiError('Sin conexión', 0))
    montar()
    expect(await screen.findByText(/descargado en este celular/)).toBeInTheDocument()
    await userEvent.selectOptions(screen.getByLabelText('Estado'), 'Canceladas')
    await waitFor(() => expect(screen.queryByText('SOL-2030-0001')).toBeNull())
    expect(screen.getByText('SOL-2030-0002')).toBeInTheDocument()
    expect(screen.queryByText('SOL-2030-0003')).toBeNull()
    await userEvent.selectOptions(screen.getByLabelText('Estado'), 'Remisionadas')
    expect(await screen.findByText('No hay solicitudes con esos filtros.')).toBeInTheDocument()
  })

  it('ver más trae la página siguiente', async () => {
    api.get.mockImplementation(responde([fila(1)], [fila(2)]))
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Ver más' }))
    expect(await screen.findByText('SOL-2030-0002')).toBeInTheDocument()
    expect(api.get).toHaveBeenCalledWith('/solicitudes/?mias=1&page=2')
  })

  // ------------------------------------------------------------ auditoría 3

  it('AUD-17: lo traído con "Ver más" queda sin señal, sin repetidas', async () => {
    api.get.mockImplementation(async (ruta) => {
      if (ruta.includes('page=2')) return { results: [fila(2), fila(1)], next: null } // la 2 cambió de página
      if (ruta.startsWith('/solicitudes/?'))
        return { results: [fila(3), fila(2)], next: 'http://x/api/solicitudes/?mias=1&page=2' }
      return { id: ruta.split('/')[2], version: 1 } // detalle de las corregibles
    })
    const { unmount } = montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Ver más' }))
    expect(await screen.findByText('SOL-2030-0001')).toBeInTheDocument()
    expect(screen.getAllByText('SOL-2030-0002')).toHaveLength(1)
    await waitFor(async () =>
      expect((await leerDato('mis_solicitudes_5')).map((s) => s.id)).toEqual(['u3', 'u2', 'u1']),
    )
    unmount()
    api.get.mockRejectedValue(new ApiError('Sin conexión', 0))
    montar()
    expect(await screen.findByText('SOL-2030-0001')).toBeInTheDocument() // también la de la página 2
    expect(screen.getAllByRole('row')).toHaveLength(4) // encabezado + 3
  })

  it('AUD-17: una búsqueda suma a la copia y no la reemplaza', async () => {
    api.get.mockImplementation(async (ruta) =>
      ruta.includes('numero=') ? { results: [fila(9)], next: null } : { results: [fila(1), fila(2)], next: null },
    )
    const { unmount } = montar()
    await screen.findByText('SOL-2030-0002')
    await userEvent.type(screen.getByLabelText('Buscar por número'), '9')
    expect(await screen.findByText('SOL-2030-0009')).toBeInTheDocument()
    await waitFor(async () => expect((await leerDato('mis_solicitudes_5')).length).toBe(3))
    unmount()
  })

  it('AUD-18: una respuesta vieja que llega tarde no reemplaza la de la última búsqueda', async () => {
    let soltarVieja
    api.get.mockImplementation((ruta) => {
      if (ruta.includes('numero=1'))
        return new Promise((r) => (soltarVieja = () => r({ results: [fila(1)], next: null })))
      if (ruta.includes('numero=')) return Promise.resolve({ results: [fila(7)], next: null })
      return Promise.resolve({ results: [], next: null })
    })
    montar()
    const caja = screen.getByLabelText('Buscar por número')
    await userEvent.type(caja, '1')
    await waitFor(() => expect(soltarVieja).toBeDefined())
    await userEvent.clear(caja)
    await userEvent.type(caja, '7')
    expect(await screen.findByText('SOL-2030-0007')).toBeInTheDocument()
    soltarVieja()
    await new Promise((r) => setTimeout(r, 30))
    expect(screen.queryByText('SOL-2030-0001')).toBeNull()
    expect(screen.getByText('SOL-2030-0007')).toBeInTheDocument()
  })

  it('AUD-21: un 403 no muestra la copia local; un 500 sí, con aviso', async () => {
    api.get.mockImplementation(responde([fila(1)]))
    const { unmount } = montar()
    await screen.findByText('SOL-2030-0001')
    unmount()
    api.get.mockRejectedValue(new ApiError('No tienes permiso.', 403))
    const otro = montar()
    expect(await screen.findByText('No tienes permiso.')).toBeInTheDocument()
    expect(screen.queryByText('SOL-2030-0001')).toBeNull()
    otro.unmount()
    api.get.mockRejectedValue(new ApiError('Error del servidor (502).', 502))
    montar()
    expect(await screen.findByText('SOL-2030-0001')).toBeInTheDocument()
    expect(screen.getByText(/El sistema no responde/)).toBeInTheDocument()
  })

  it('AUD-19: una descarga que empezó antes de cerrar sesión no vuelve a escribir después', async () => {
    const marca = await marcaSesion()
    await borrarAlSalir(5) // cierre de sesión mientras la descarga seguía
    expect(await guardarSiVigente('mis_solicitudes_5', [fila(1)], { marca })).toBe(false)
    expect(await leerDato('mis_solicitudes_5')).toBeNull()
    // Y una copia con versión mayor no la pisa una respuesta vieja
    const nueva = await marcaSesion()
    await guardarSiVigente('solicitud_5_u1', { id: 'u1', version: 5 }, { marca: nueva, siMasNueva: true })
    expect(await guardarSiVigente('solicitud_5_u1', { id: 'u1', version: 4 }, { marca: nueva, siMasNueva: true })).toBe(
      false,
    )
    expect((await leerDato('solicitud_5_u1')).version).toBe(5)
  })

  it('AUD-33: la descarga del detalle usa la marca de cuando se pidió la lista, no la de una sesión posterior', async () => {
    const marca = await marcaSesion() // se pidió la lista
    await borrarAlSalir(5) // cerró sesión y entró de nuevo antes de bajar el detalle
    await marcaSesion()
    api.get.mockResolvedValue({ id: 'u1', version: 1, estado: 'DEVUELTA' })
    await guardarParaSinSenal(5, [fila(1)], marca)
    expect(api.get).not.toHaveBeenCalled()
    expect(await leerDato('solicitud_5_u1')).toBeNull()
  })

  it('AUD-33: si cierra sesión a mitad de las descargas, no sigue bajando ni escribe', async () => {
    const marca = await marcaSesion()
    api.get.mockImplementation(async (ruta) => {
      if (ruta.includes('u1')) await borrarAlSalir(5) // el cierre llega mientras baja la primera
      return { id: ruta.split('/')[2], version: 1 }
    })
    await guardarParaSinSenal(5, [fila(1), fila(2)], marca)
    expect(api.get).toHaveBeenCalledTimes(1)
    expect(await leerDato('solicitud_5_u1')).toBeNull()
    expect(await leerDato('solicitud_5_u2')).toBeNull()
  })

  it('AUD-34: dos uniones a la vez no pierden filas (leer, unir y escribir en una transacción)', async () => {
    const marca = await marcaSesion()
    await Promise.all([
      guardarEnLista(5, [fila(1)], marca),
      guardarEnLista(5, [fila(2)], marca),
      guardarEnLista(5, [fila(3)], marca),
    ])
    expect((await leerDato('mis_solicitudes_5')).map((s) => s.id).sort()).toEqual(['u1', 'u2', 'u3'])
  })
})
