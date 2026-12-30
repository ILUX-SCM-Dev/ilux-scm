import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

// Excel consolidado (#53). Datos sintéticos
const app = vi.hoisted(() => ({
  maestros: {
    proyectos: [{ id: 1, nombre: 'Obra norte' }],
    clientes: [{ id: 5, nombre: 'Cliente demo' }],
    catalogo: [
      { id: 10, codigo: '100', nombre: 'Cable' },
      { id: 20, codigo: '200', nombre: 'Tubo' },
    ],
  },
}))
const archivados = { proyectos: [{ id: 70, nombre: 'Obra vieja' }], clientes: [{ id: 30, nombre: 'Cliente viejo' }] }
vi.mock('../componentes/useArchivados.js', () => ({ useArchivados: () => archivados })) // cómo se piden: en su prueba
vi.mock('../contexto.jsx', () => ({ useApp: () => app }))
const { api, descargar } = vi.hoisted(() => ({ api: { get: vi.fn() }, descargar: vi.fn() }))
vi.mock('../api.js', async (orig) => ({ ...(await orig()), api, descargar }))
const { default: Reportes } = await import('./Reportes.jsx')
const { parametros } = await import('./filtrosReporte.js')

beforeEach(() => {
  vi.clearAllMocks()
  api.get.mockResolvedValue({ solicitantes: [{ id: 7, nombre: 'Ana Ruiz' }], receptores: [] })
})

describe('Reportes: Excel consolidado (#53)', () => {
  it('arma la URL solo con los filtros llenos', () => {
    expect(parametros({ desde: '', proyecto: '1', conductor: ' Luis ' }, [])).toBe('?proyecto=1&conductor=Luis')
    expect(parametros({ desde: '' }, [])).toBe('')
    expect(parametros({}, [{ id: 10 }, { id: 20 }])).toBe('?materiales=10%2C20')
  })

  it('descarga con los filtros elegidos, incluidos los materiales', async () => {
    descargar.mockResolvedValue()
    render(<Reportes />)
    await userEvent.selectOptions(screen.getByLabelText('Proyecto'), '1')
    await screen.findByRole('option', { name: 'Ana Ruiz' }) // la lista de personas llega del servidor
    await userEvent.selectOptions(screen.getByLabelText('Solicitante'), '7')
    await userEvent.selectOptions(screen.getByLabelText('Estado'), 'ANULADA')
    await userEvent.type(screen.getByRole('combobox', { name: 'Materiales' }), 'tubo{ArrowDown}{Enter}')
    expect(screen.getByRole('list', { name: 'Materiales elegidos' })).toHaveTextContent('200 · Tubo')
    await userEvent.click(screen.getByRole('button', { name: /Descargar Excel/ }))
    expect(api.get).toHaveBeenCalledWith('/reportes/personas/')
    expect(descargar).toHaveBeenCalledWith(
      '/reportes/consolidado/?proyecto=1&solicitante=7&estado=ANULADA&materiales=20',
      'SCM_consolidado.xlsx',
    )
    await userEvent.click(screen.getByRole('button', { name: 'Quitar Tubo' }))
    expect(screen.queryByRole('list', { name: 'Materiales elegidos' })).toBeNull()
  })

  it('si el Excel quedó acotado lo dice y conserva los filtros (AUD-57)', async () => {
    descargar.mockResolvedValueOnce({ acotado: true }).mockResolvedValueOnce({ acotado: false })
    render(<Reportes />)
    await userEvent.selectOptions(screen.getByLabelText('Proyecto'), '1')
    await userEvent.click(screen.getByRole('button', { name: /Descargar Excel/ }))
    expect(await screen.findByText(/no trae todo/)).toHaveAttribute('role', 'status')
    expect(screen.getByLabelText('Proyecto')).toHaveValue('1')
    await userEvent.click(screen.getByRole('button', { name: /Descargar Excel/ }))
    await vi.waitFor(() => expect(screen.queryByText(/no trae todo/)).toBeNull())
  })

  it('muestra el error del servidor (por ejemplo, fechas al revés)', async () => {
    descargar.mockRejectedValue(new Error('La fecha final es anterior a la inicial.'))
    render(<Reportes />)
    await userEvent.click(screen.getByRole('button', { name: /Descargar Excel/ }))
    expect(await screen.findByRole('alert')).toHaveTextContent('La fecha final es anterior a la inicial.')
  })
})

it('AUD-138: los archivados salen aparte y sirven para filtrar', async () => {
  descargar.mockResolvedValue()
  render(<Reportes />)
  for (const [campo, nombre] of [
    ['Proyecto', 'Obra vieja'],
    ['Cliente', 'Cliente viejo'],
  ]) {
    const opcion = within(screen.getByLabelText(campo)).getByRole('option', { name: nombre })
    expect(opcion.closest('optgroup')).toHaveAttribute('label', 'Archivados')
  }
  await userEvent.selectOptions(screen.getByLabelText('Proyecto'), 'Obra vieja')
  await userEvent.click(screen.getByRole('button', { name: /Descargar Excel/ }))
  expect(descargar).toHaveBeenCalledWith('/reportes/consolidado/?proyecto=70', 'SCM_consolidado.xlsx')
})

it('AUD-138: el número de servicio se escribe como lo muestra la app; si está mal, no baja sin ese filtro', async () => {
  descargar.mockResolvedValue()
  render(<Reportes />)
  const campo = () => screen.getByLabelText('Número de servicio')
  await userEvent.type(campo(), '15.943')
  expect(campo()).toHaveValue('15.943')
  await userEvent.click(screen.getByRole('button', { name: /Descargar Excel/ }))
  expect(descargar).toHaveBeenCalledWith('/reportes/consolidado/?servicio=15943', 'SCM_consolidado.xlsx')
  descargar.mockClear()
  await userEvent.clear(campo())
  await userEvent.type(campo(), '1,5')
  await userEvent.click(screen.getByRole('button', { name: /Descargar Excel/ }))
  expect(descargar).not.toHaveBeenCalled()
  expect(screen.getByRole('alert')).toHaveTextContent('Corrige el número que está en rojo: Número de servicio.')
  await userEvent.click(screen.getByRole('button', { name: 'Limpiar filtros' }))
  expect(campo()).toHaveValue('')
  expect(screen.queryByRole('alert')).toBeNull()
})
