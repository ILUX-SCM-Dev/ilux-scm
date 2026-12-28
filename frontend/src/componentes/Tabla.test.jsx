import { render, screen, within } from '@testing-library/react'
import { expect, it } from 'vitest'
import Tabla from './Tabla.jsx'

const COLUMNAS = [
  ['Código', 'corto'],
  ['Elemento', 'nombre'],
  ['Cantidad', 'cantidad'],
]

it('cada celda sabe su encabezado y su lugar en la tarjeta (AUD-104)', () => {
  render(
    <Tabla etiqueta="Elementos" columnas={COLUMNAS}>
      {['EJ-1', 'EJ-2'].map((c) => (
        <tr key={c} className="fila-nueva">
          <td>{c}</td>
          <td className="muted">Cable</td>
          <td>12</td>
        </tr>
      ))}
    </Tabla>,
  )
  const region = screen.getByRole('region', { name: 'Elementos' })
  const filas = within(region).getAllByRole('row')
  expect(filas).toHaveLength(3)
  expect(filas[1]).toHaveClass('fila-nueva')
  const celdas = within(filas[1]).getAllByRole('cell')
  expect(celdas.map((c) => [c.dataset.titulo, c.dataset.lugar, c.textContent])).toEqual([
    ['Código', 'corto', 'EJ-1'],
    ['Elemento', 'nombre', 'Cable'],
    ['Cantidad', 'cantidad', '12'],
  ])
  expect(celdas[2]).toHaveClass('num')
  expect(celdas[1]).toHaveClass('muted')
})

it('sigue siendo una tabla para el lector de pantalla, sin repetir el contenido', () => {
  render(
    <Tabla etiqueta="Elementos" columnas={COLUMNAS}>
      <tr>
        <td colSpan={3}>Sin elementos.</td>
      </tr>
    </Tabla>,
  )
  // display: block le quita el significado a <table>: los role van escritos
  for (const e of document.querySelectorAll('table, thead, tbody, tr, th, td')) expect(e).toHaveAttribute('role')
  expect(screen.getAllByRole('columnheader').map((e) => e.textContent)).toEqual(['Código', 'Elemento', 'Cantidad'])
  expect(screen.getAllByText('Sin elementos.')).toHaveLength(1)
  expect(screen.getByRole('cell')).toHaveAttribute('data-lugar', 'nombre')
})
