import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { readFileSync } from 'fs'
import { describe, expect, it, vi } from 'vitest'

// AUD-03: archivar en masa desde el importador se confirma con el número exacto de la vista previa
vi.mock('../contexto.jsx', () => ({
  useApp: () => ({
    puede: (a) => a === 'catalogo.gestionar',
    avisar: vi.fn(),
    cargarMaestros: vi.fn(),
    user: { perfil: 'LIDER' },
    maestros: { unidades: [], catalogo: [], proyectos: [] },
  }),
}))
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
