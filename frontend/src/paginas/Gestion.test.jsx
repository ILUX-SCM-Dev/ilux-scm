import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { readFileSync } from 'fs'
import { beforeEach, describe, expect, it, vi } from 'vitest'

// AUD-03: archivar en masa desde el importador se confirma con el número exacto de la vista previa
const avisar = vi.fn()
vi.mock('../contexto.jsx', () => ({
  useApp: () => ({
    puede: (a) => a === 'catalogo.gestionar',
    avisar: (...a) => avisar(...a),
    cargarMaestros: vi.fn(),
    user: { perfil: 'LIDER' },
    maestros: { unidades: UNIDADES, catalogo: [], proyectos: [] },
  }),
}))
const UNIDADES = [
  { codigo: 'MT', nombre: 'Metro' },
  { codigo: 'UNIDAD', nombre: 'Unidad' },
]
const resumen = { filas: 1, nuevos: 0, actualizados: 0, sin_cambios: 1, a_archivar: 2, errores: 0 }
const api = {
  get: vi.fn(() => Promise.resolve({ results: [], count: 0, next: null })),
  upload: vi.fn((ruta, f) =>
    Promise.resolve(
      f.get('vista_previa') ? { resumen, errores: [], muestra: [] } : { creados: 0, actualizados: 0, desactivados: 2 },
    ),
  ),
  post: vi.fn(),
  patch: vi.fn(),
}
vi.mock('../api.js', () => ({ api, descargar: vi.fn() }))
const { default: Gestion } = await import('./Gestion.jsx')

describe('importador: archivar en masa', () => {
  it('no deja aplicar sin confirmar y manda el número confirmado', async () => {
    render(<Gestion />, { wrapper: MemoryRouter })
    await userEvent.upload(screen.getByTestId('archivo'), new File(['codigo,nombre\n'], 'c.csv', { type: 'text/csv' }))
    await userEvent.click(screen.getByLabelText(/Archivar los que no vengan/))
    await userEvent.click(screen.getByRole('button', { name: 'Revisar archivo' }))
    const aplicar = await screen.findByRole('button', { name: 'Aplicar importación' })
    expect(aplicar).toBeDisabled()
    await userEvent.click(screen.getByLabelText(/Confirmo archivar 2 elemento/))
    await userEvent.click(aplicar)
    await waitFor(() => expect(api.upload).toHaveBeenCalledTimes(2))
    const enviado = api.upload.mock.calls[1][1]
    expect([enviado.get('confirmar_archivar'), enviado.get('vista_previa')]).toEqual(['2', null])
    expect(await screen.findByText(/2 archivados/)).toBeInTheDocument()
  })
})

it('AUD-137: la vista previa nombra los grupos que se van a crear', async () => {
  api.upload.mockResolvedValueOnce({ resumen, errores: [], muestra: [], grupos_nuevos: ['EPP', 'VARIOS'] })
  render(<Gestion />, { wrapper: MemoryRouter })
  await userEvent.upload(screen.getByTestId('archivo'), new File(['x'], 'c.csv', { type: 'text/csv' }))
  await userEvent.click(screen.getByRole('button', { name: 'Revisar archivo' }))
  expect(await screen.findByText('EPP, VARIOS')).toBeInTheDocument()
  expect(screen.getByRole('status')).toHaveTextContent(/Se van a crear estos grupos: EPP, VARIOS/)
})

it('#338: en Catálogo nada baja de 16 px, ni las columnas del importador ni las de la tabla', async () => {
  render(<Gestion />, { wrapper: MemoryRouter })
  for (const e of [screen.getByText('codigo'), screen.getByRole('region', { name: 'Catálogo de ítems' })])
    expect(e.closest('.letra-16')).not.toBeNull()
  // vitest no aplica el CSS: se mira que la regla incluya esos nombres
  expect(readFileSync('src/styles.css', 'utf8')).toMatch(/\.letra-16 code \{\s*font-size: 1rem/)
})

describe('AUD-137: corregir un ítem del catálogo', () => {
  const m = {
    id: 5,
    codigo: '100',
    nombre: 'CABLE 12',
    grupo: 'CABLES',
    unidad: 'ROLLO',
    tipo: 'MATERIAL',
    activo: true,
  }
  beforeEach(() => {
    vi.clearAllMocks()
    api.get.mockResolvedValue({ results: [m, { ...m, id: 6, codigo: '200', nombre: 'TUBO' }], count: 2, next: null })
    api.patch.mockImplementation(async (_, d) => ({ ...m, ...d, grupo: d.grupo_nombre ?? m.grupo }))
  })
  const abrir = async () => {
    render(<Gestion />, { wrapper: MemoryRouter })
    await userEvent.click((await screen.findAllByRole('button', { name: 'Editar' }))[0])
    return within(screen.getByRole('form', { name: 'Editar 100: CABLE 12' }))
  }
  const poner = async (campo, v) => {
    await userEvent.clear(campo)
    await userEvent.type(campo, v)
  }

  it('«Editar» abre debajo de su fila, sin el código, y dice que lo ya hecho no cambia', async () => {
    const f = await abrir()
    expect(screen.getByText('CABLE 12').closest('tr').nextSibling).toContainElement(f.getByLabelText(/^Nombre/))
    expect(f.queryByLabelText(/Código/)).toBeNull()
    expect(f.getByText(/ya hechas siguen como están/)).toBeInTheDocument()
    expect(f.getByLabelText(/^Unidad/)).toHaveValue('ROLLO') // aunque esté desactivada
  })

  it.each([
    ['Nombre', (e) => poner(e, 'CABLE 14'), { nombre: 'CABLE 14' }],
    ['Grupo', (e) => poner(e, 'ALAMBRES'), { grupo_nombre: 'ALAMBRES' }],
    ['Unidad', (e) => userEvent.selectOptions(e, 'MT'), { unidad: 'MT' }],
    ['Tipo', (e) => userEvent.selectOptions(e, 'EQUIPO'), { tipo: 'EQUIPO' }],
  ])('%s: se manda solo lo que cambió y dice qué quedó', async (campo, cambiar, enviado) => {
    const f = await abrir()
    await cambiar(f.getByLabelText(new RegExp('^' + campo)))
    await userEvent.click(f.getByRole('button', { name: 'Guardar' }))
    await waitFor(() => expect(screen.queryByRole('form', { name: /^Editar/ })).toBeNull())
    expect(api.patch.mock.calls).toEqual([['/materiales/5/', enviado]])
    expect(avisar).toHaveBeenCalledWith(expect.stringMatching(/quedó actualizado.*no cambian/))
  })

  it('si el servidor no lo acepta, lo escrito sigue ahí con el motivo', async () => {
    api.patch.mockRejectedValue(new Error('Unidad desconocida.'))
    const f = await abrir()
    await poner(f.getByLabelText(/^Nombre/), 'OTRO')
    await userEvent.click(f.getByRole('button', { name: 'Guardar' }))
    expect(await f.findByRole('alert')).toHaveTextContent('Unidad desconocida.')
    expect(f.getByLabelText(/^Nombre/)).toHaveValue('OTRO')
  })

  it('al cambiar el tipo o «Activo» en la fila, un mensaje dice qué quedó', async () => {
    render(<Gestion />, { wrapper: MemoryRouter })
    await userEvent.selectOptions(await screen.findByLabelText('Tipo de CABLE 12'), 'EQUIPO')
    await waitFor(() => expect(avisar).toHaveBeenLastCalledWith('«CABLE 12» quedó como Equipo.'))
    await userEvent.click(screen.getByLabelText('Activo CABLE 12'))
    await waitFor(() =>
      expect(avisar).toHaveBeenLastCalledWith(expect.stringMatching(/quedó inactivo: ya no se puede/)),
    )
  })

  it('un ítem nuevo pide elegir el tipo, y sin grupo queda en VARIOS', async () => {
    api.post.mockImplementation(async (_, d) => ({ ...m, ...d, grupo: 'VARIOS' }))
    render(<Gestion />, { wrapper: MemoryRouter })
    const f = within(screen.getByRole('button', { name: 'Crear' }).closest('form'))
    const tipo = f.getByLabelText('Tipo')
    expect(tipo).toHaveValue('')
    expect(tipo).toBeRequired()
    await userEvent.type(f.getByLabelText('Código'), 'H1')
    await userEvent.type(f.getByLabelText('Nombre'), 'TALADRO')
    await userEvent.selectOptions(tipo, 'HERRAMIENTA')
    await userEvent.click(f.getByRole('button', { name: 'Crear' }))
    const enviado = { codigo: 'H1', nombre: 'TALADRO', unidad: 'UNIDAD', tipo: 'HERRAMIENTA' }
    expect(api.post).toHaveBeenCalledWith('/materiales/', enviado)
    await waitFor(() => expect(tipo).toHaveValue('')) // el siguiente también se elige
    expect(avisar).toHaveBeenCalledWith('«TALADRO» quedó creado como Herramienta, en el grupo VARIOS.')
  })
})
