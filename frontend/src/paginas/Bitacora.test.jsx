import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api.js'

const { api } = vi.hoisted(() => ({ api: { get: vi.fn() } }))
vi.mock('../api.js', async (orig) => ({ ...(await orig()), api }))
const { default: Bitacora } = await import('./Bitacora.jsx')

const OPCIONES = {
  acciones: [
    { valor: 'FIRMAR', nombre: 'Firmó' },
    { valor: 'ANULAR', nombre: 'Anuló' },
  ],
  modelos: [
    { valor: 'remisiones.Remision', nombre: 'Remisión' },
    { valor: 'sistema', nombre: 'Sesión y sistema' },
  ],
  personas: [
    { id: 4, nombre: 'Laura', activo: true },
    { id: 9, nombre: 'Ex Empleado', activo: false },
  ],
}
const fila = (id, extra = {}) => ({
  id,
  fecha: '2030-01-07T15:00:00Z',
  fecha_dispositivo: null,
  usuario_nombre: 'Laura',
  accion: 'ANULAR',
  accion_nombre: 'Anuló',
  modelo: 'remisiones.Remision',
  modelo_nombre: 'Remisión',
  objeto_id: 'r1',
  objeto_texto: 'Remisión 5121',
  cambios: { estado: ['Despachada', 'Anulada'] },
  detalle: 'Obra equivocada',
  ip: '10.0.0.9',
  dispositivo: 'Navegador de prueba',
  ...extra,
})
const pagina = (results, extra = {}) => ({ count: results.length, next: null, previous: null, results, ...extra })

function rutas(respuesta) {
  api.get.mockImplementation(async (p) => {
    if (p === '/bitacora/opciones/') return OPCIONES
    return typeof respuesta === 'function' ? respuesta(p) : respuesta
  })
}
const montar = () =>
  render(
    <MemoryRouter>
      <Bitacora />
    </MemoryRouter>,
  )
const consultas = () => api.get.mock.calls.map(([p]) => p).filter((p) => p !== '/bitacora/opciones/')

describe('Bitácora con filtros (#166)', () => {
  beforeEach(() => {
    api.get.mockReset()
  })

  it('muestra cada registro con quién, qué, el objeto enlazado, el motivo, los cambios, la IP y el dispositivo', async () => {
    rutas(
      pagina([
        fila(2),
        fila(1, {
          accion: 'INICIO_FALLIDO',
          accion_nombre: 'Intento fallido de inicio de sesión',
          usuario_nombre: 'intruso',
          modelo: '',
          modelo_nombre: 'Sesión y sistema',
          objeto_id: '',
          objeto_texto: '',
          cambios: {},
          detalle: '',
        }),
      ]),
    )
    montar()
    expect(await screen.findByRole('heading', { name: '2 registros' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Remisión 5121' })).toHaveAttribute('href', '/despachos/r1')
    expect(screen.getByText(/Obra equivocada/)).toBeInTheDocument()
    expect(screen.getByText('Despachada → Anulada')).toBeInTheDocument()
    expect(screen.getAllByText('IP 10.0.0.9 · Navegador de prueba')).toHaveLength(2)
    expect(screen.getByText('Intento fallido de inicio de sesión')).toBeInTheDocument()
    // Las personas desactivadas siguen en el filtro: su historial está en la bitácora
    expect(await screen.findByRole('option', { name: 'Ex Empleado (desactivado)' })).toBeInTheDocument()
  })

  it('AUD-143: dice el equipo y el navegador en palabras; el dato completo queda plegado', async () => {
    const ua =
      'Mozilla/5.0 (Linux; Android 14; SM-A15) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36'
    rutas(pagina([fila(1, { dispositivo: ua })]))
    montar()
    const resumen = await screen.findByText('Celular Android, Chrome')
    expect(resumen.tagName).toBe('SUMMARY')
    expect(resumen.parentElement).not.toHaveAttribute('open')
    expect(resumen.parentElement).toHaveTextContent(`IP 10.0.0.9 · ${ua}`)
  })

  it('los filtros arman la consulta; limpiar la vuelve a la general', async () => {
    rutas(pagina([fila(1)]))
    montar()
    await screen.findByRole('heading', { name: '1 registro' })
    await screen.findByRole('option', { name: 'Laura' })
    await userEvent.selectOptions(screen.getByLabelText('Persona'), '4')
    await userEvent.selectOptions(screen.getByLabelText('Acción'), 'ANULAR')
    await userEvent.selectOptions(screen.getByLabelText('Tipo'), 'sistema')
    await userEvent.type(screen.getByLabelText('Buscar'), '5121')
    await waitFor(() => expect(consultas()).toContain('/bitacora/?usuario=4&accion=ANULAR&modelo=sistema&q=5121'))
    await userEvent.click(screen.getByRole('button', { name: 'Limpiar filtros' }))
    await waitFor(() => expect(consultas().at(-1)).toBe('/bitacora/'))
  })

  it('«Cargar más» pide la página siguiente y no repite registros', async () => {
    rutas((p) =>
      p.includes('page=2')
        ? pagina([fila(2), fila(1)], { count: 3 })
        : pagina([fila(3), fila(2)], { count: 3, next: 'http://x/api/bitacora/?page=2' }),
    )
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Cargar más (1 restantes)' }))
    await waitFor(() => expect(consultas()).toContain('/bitacora/?page=2'))
    await waitFor(() => expect(screen.getAllByRole('link', { name: 'Remisión 5121' })).toHaveLength(3))
    expect(screen.queryByRole('button', { name: /Cargar más/ })).toBeNull()
  })

  it('un filtro que no vale se marca en su campo', async () => {
    rutas(async () => {
      throw new ApiError('Revisa los datos.', 400, 'validacion', {
        hasta: ['La fecha final es anterior a la inicial.'],
      })
    })
    montar()
    const hasta = screen.getByLabelText('Hasta')
    expect(await screen.findByText('La fecha final es anterior a la inicial.')).toBeInTheDocument()
    expect(hasta).toHaveAttribute('aria-invalid', 'true')
    expect(within(hasta.closest('label')).getByText('La fecha final es anterior a la inicial.')).toBeInTheDocument()
  })

  it('sin resultados lo dice', async () => {
    rutas(pagina([]))
    montar()
    expect(await screen.findByText('No hay registros con esos filtros')).toBeInTheDocument()
  })
})
