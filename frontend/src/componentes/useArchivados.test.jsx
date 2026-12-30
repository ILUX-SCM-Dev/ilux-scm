import { render, screen, waitFor } from '@testing-library/react'
import { beforeEach, expect, it, vi } from 'vitest'

const { api } = vi.hoisted(() => ({ api: { get: vi.fn() } }))
vi.mock('../api.js', () => ({ api }))
const { default: OpcionesObra } = await import('./OpcionesObra.jsx')
const { useArchivados } = await import('./useArchivados.js')

function Filtro({ pedir }) {
  const { proyectos } = useArchivados(pedir)
  return (
    <select aria-label="Proyecto">
      <OpcionesObra vigentes={[{ id: 1, nombre: 'Obra norte' }]} archivados={proyectos} />
    </select>
  )
}
const nombres = () => screen.getAllByRole('option').map((o) => o.textContent)
beforeEach(() => {
  vi.clearAllMocks()
  api.get.mockImplementation(async (ruta) =>
    ruta === '/proyectos/?archivado=1'
      ? [
          { id: 1, nombre: 'Obra norte' }, // recién archivada: la copia todavía la trae como vigente
          { id: 2, nombre: 'Obra vieja' },
        ]
      : [],
  )
})

it('AUD-138: los archivados van en su grupo, sin repetir, y se vuelven a pedir cuando cambian', async () => {
  render(<Filtro />)
  expect(await screen.findByRole('group', { name: 'Archivados' })).toHaveTextContent('Obra vieja')
  expect(nombres()).toEqual(['Todos', 'Obra norte', 'Obra vieja'])
  expect(api.get).toHaveBeenCalledTimes(2)
  window.dispatchEvent(new CustomEvent('ilux:aviso', { detail: { tipo: 'proyectos.cambio', id: '*' } }))
  await waitFor(() => expect(api.get).toHaveBeenCalledTimes(4))
})

it('sin respuesta quedan los vigentes, y donde no se necesitan no se piden', async () => {
  api.get.mockRejectedValue(new Error('Sin conexión'))
  const { unmount } = render(<Filtro />)
  await waitFor(() => expect(api.get).toHaveBeenCalled())
  expect(nombres()).toEqual(['Todos', 'Obra norte'])
  unmount()
  vi.clearAllMocks()
  render(<Filtro pedir={false} />)
  expect(api.get).not.toHaveBeenCalled()
})
