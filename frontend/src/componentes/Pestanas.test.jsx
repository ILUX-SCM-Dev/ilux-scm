import { fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it, vi } from 'vitest'
import Pestanas from './Pestanas.jsx'

// jsdom no mide: se le dan los anchos de un celular
it('avisa que hay más pestañas y a qué lado (AUD-98)', async () => {
  const lista = [
    ['a', 'Una'],
    ['b', 'Otra'],
  ]
  const medidas = { clientWidth: 300, scrollWidth: 600 }
  for (const [k, v] of Object.entries(medidas)) vi.spyOn(HTMLElement.prototype, k, 'get').mockReturnValue(v)
  const onCambio = vi.fn()
  const { container } = render(<Pestanas lista={lista} activa="a" onCambio={onCambio} etiqueta="Ver" />)
  const caja = container.firstChild
  const barra = screen.getByRole('tablist', { name: 'Ver' })
  barra.scrollLeft = 0
  fireEvent.scroll(barra)
  expect(caja.className).toBe('tabs-caja hay-despues')
  barra.scrollLeft = 300
  fireEvent.scroll(barra)
  expect(caja.className).toBe('tabs-caja hay-antes')
  await userEvent.click(screen.getByRole('tab', { name: 'Otra' }))
  expect(onCambio).toHaveBeenCalledWith('b')
  vi.restoreAllMocks()
})
