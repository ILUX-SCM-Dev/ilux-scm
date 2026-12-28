import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Link, MemoryRouter, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { useFiltrosUrl } from './useFiltrosUrl.js'

const VACIO = { q: '', estado: 'atender' }
function Lista() {
  const [f, setF] = useFiltrosUrl(VACIO)
  const dir = useLocation()
  return (
    <>
      <input aria-label="Buscar" value={f.q} onChange={(e) => setF({ ...f, q: e.target.value })} />
      <button onClick={() => setF({ ...f, estado: 'CANCELADA' })}>Canceladas</button>
      <button onClick={() => setF({ ...f, estado: 'atender' })}>Por atender</button>
      <p>estado: {f.estado}</p>
      <p data-testid="dir">{dir.pathname + dir.search}</p>
      <Link to="/lista">Menú</Link>
      <Link to="/detalle">Detalle</Link>
    </>
  )
}
function Detalle() {
  const nav = useNavigate()
  return <button onClick={() => nav(-1)}>Atrás</button>
}
const abrir = (dir) =>
  render(
    <MemoryRouter initialEntries={[dir]}>
      <Routes>
        <Route path="/lista" element={<Lista />} />
        <Route path="/detalle" element={<Detalle />} />
      </Routes>
    </MemoryRouter>,
  )
const dir = () => screen.getByTestId('dir').textContent

describe('filtros en la dirección (AUD-105)', () => {
  it('un enlace abre la lista ya filtrada', () => {
    abrir('/lista?q=obra&estado=DEVUELTA')
    expect(screen.getByLabelText('Buscar')).toHaveValue('obra')
    expect(screen.getByText('estado: DEVUELTA')).toBeInTheDocument()
  })

  it('cambiar un filtro lo escribe en la dirección, sin perder letras; el valor por defecto no se escribe', async () => {
    abrir('/lista')
    await userEvent.type(screen.getByLabelText('Buscar'), 'obra norte')
    await userEvent.click(screen.getByText('Canceladas'))
    expect(screen.getByLabelText('Buscar')).toHaveValue('obra norte')
    expect(dir()).toBe('/lista?q=obra+norte&estado=CANCELADA')
    await userEvent.click(screen.getByText('Por atender'))
    expect(dir()).toBe('/lista?q=obra+norte')
  })

  it('Atrás devuelve la lista con sus filtros y el enlace del menú la deja sin ninguno', async () => {
    abrir('/lista')
    await userEvent.click(screen.getByText('Canceladas'))
    await userEvent.click(screen.getByText('Detalle'))
    await userEvent.click(screen.getByText('Atrás'))
    expect(screen.getByText('estado: CANCELADA')).toBeInTheDocument()
    await userEvent.click(screen.getByText('Menú'))
    expect(screen.getByText('estado: atender')).toBeInTheDocument()
    expect(dir()).toBe('/lista')
  })
})
