import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { describe, expect, it } from 'vitest'
import Elementos from './Elementos.jsx'
import { aPayload, solicitudVacia } from './formulario.js'

const CATALOGO = [
  { id: 1, codigo: '100', nombre: 'Cable eléctrico 12 AWG', unidad: 'MT', tipo: 'MATERIAL', admite_decimales: true },
  { id: 2, codigo: '200', nombre: 'Tornillo drywall', unidad: 'UND', tipo: 'MATERIAL', admite_decimales: false },
  { id: 3, codigo: '609011-1', nombre: 'Pala', unidad: 'UND', tipo: 'HERRAMIENTA', admite_decimales: false },
]

function Formulario({ inicial = solicitudVacia(), catalogo = CATALOGO, alCambiar = () => {} }) {
  const [form, setForm] = useState(inicial)
  alCambiar(form)
  return <Elementos form={form} cambiar={(p) => setForm((f) => ({ ...f, ...p }))} catalogo={catalogo} />
}

async function agregar(busqueda, opcion, cantidad) {
  await userEvent.type(screen.getByRole('combobox', { name: /Buscar elemento|Editar fila/ }), busqueda)
  await userEvent.click(await screen.findByRole('option', { name: new RegExp(opcion) }))
  const campo = screen.getByLabelText('Cantidad')
  await userEvent.clear(campo)
  await userEvent.type(campo, cantidad)
  await userEvent.click(screen.getByRole('button', { name: /Agregar|Cambiar en la lista/ }))
}

describe('Elementos de la solicitud (#29)', () => {
  it('busca sin tildes ni mayúsculas, muestra la unidad y agrega a la lista', async () => {
    let ultimo
    render(<Formulario alCambiar={(f) => (ultimo = f)} />)
    await userEvent.type(screen.getByRole('combobox', { name: /Buscar elemento/ }), 'ELECTRICO')
    await userEvent.click(await screen.findByRole('option', { name: /Cable eléctrico/ }))
    expect(screen.getByTestId('unidad')).toHaveTextContent('MT')
    await userEvent.type(screen.getByLabelText('Cantidad'), '12,5')
    await userEvent.click(screen.getByRole('button', { name: /Agregar/ }))
    const filas = within(screen.getByRole('region', { name: 'Elementos de la solicitud' })).getAllByRole('row')
    expect(filas[1]).toHaveTextContent('100Cable eléctrico 12 AWGMT12,5')
    expect(ultimo.elementos).toMatchObject([{ material: 1, codigo: '100', cantidad: 12.5 }])
  })

  it('también encuentra por código', async () => {
    render(<Formulario />)
    await userEvent.type(screen.getByRole('combobox', { name: /Buscar elemento/ }), '609011')
    expect(await screen.findByRole('option', { name: /Pala/ })).toBeInTheDocument()
  })

  it('no admite decimales en unidades enteras', async () => {
    let ultimo
    render(<Formulario alCambiar={(f) => (ultimo = f)} />)
    await userEvent.type(screen.getByRole('combobox', { name: /Buscar elemento/ }), 'tornillo')
    await userEvent.click(await screen.findByRole('option', { name: /Tornillo/ }))
    expect(screen.getByText('Solo enteros.')).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText('Cantidad'), '1,5')
    // AUD-120: antes la coma se borraba y se agregaban 15
    expect(screen.getByLabelText('Cantidad')).toHaveValue('1,5')
    await userEvent.click(screen.getByRole('button', { name: /Agregar/ }))
    expect(screen.getByRole('alert')).toHaveTextContent(
      'Escribe un número entero, sin decimales: este elemento se cuenta',
    )
    expect(ultimo.elementos).toEqual([])
    await userEvent.clear(screen.getByLabelText('Cantidad'))
    await userEvent.type(screen.getByLabelText('Cantidad'), '2')
    await userEvent.click(screen.getByRole('button', { name: /Agregar/ }))
    expect(ultimo.elementos[0].cantidad).toBe(2)
  })

  it('no repite un elemento: pide editarlo', async () => {
    let ultimo
    render(<Formulario alCambiar={(f) => (ultimo = f)} />)
    await agregar('cable', 'Cable', '3')
    await agregar('cable', 'Cable', '4')
    expect(screen.getByRole('alert')).toHaveTextContent(
      '» ya está en la lista, en la fila 1. Toca «Editar» en esa fila.',
    )
    expect(ultimo.elementos).toHaveLength(1)
  })

  it('editar y eliminar', async () => {
    let ultimo
    render(<Formulario alCambiar={(f) => (ultimo = f)} />)
    await agregar('cable', 'Cable', '3')
    await agregar('tornillo', 'Tornillo', '10')
    await userEvent.click(screen.getByRole('button', { name: 'Editar Tornillo drywall' }))
    const campo = screen.getByLabelText('Cantidad')
    expect(campo).toHaveValue('10')
    await userEvent.clear(campo)
    await userEvent.type(campo, '25')
    await userEvent.click(screen.getByRole('button', { name: 'Cambiar en la lista' }))
    expect(ultimo.elementos.map((e) => [e.codigo, e.cantidad])).toEqual([
      ['100', 3],
      ['200', 25],
    ])
    await userEvent.click(screen.getByRole('button', { name: 'Eliminar Cable eléctrico 12 AWG' }))
    expect(ultimo.elementos.map((e) => e.codigo)).toEqual(['200'])
  })

  it('avisa si un elemento de la lista ya no está en el catálogo', () => {
    const inicial = {
      ...solicitudVacia(),
      elementos: [{ material: 9, codigo: '900', nombre: 'Viejo', unidad: 'UND', admite_decimales: false, cantidad: 1 }],
    }
    render(<Formulario inicial={inicial} />)
    expect(screen.getByText('Ya no está en el catálogo')).toBeInTheDocument()
  })

  it('sin catálogo en el celular lo explica', () => {
    render(<Formulario catalogo={[]} />)
    expect(screen.getByText(/No hay catálogo en este celular/)).toBeInTheDocument()
  })

  it('al servidor van material y cantidad con punto decimal', () => {
    const f = {
      ...solicitudVacia(),
      elementos: [
        { material: 1, codigo: '100', nombre: 'Cable', unidad: 'MT', admite_decimales: true, cantidad: 12.5 },
      ],
    }
    expect(aPayload(f).elementos).toEqual([{ material: 1, cantidad: '12.5', observacion: '' }])
  })
})

describe('validación de la cantidad (auditoría 2)', () => {
  it('con un texto no válido no agrega el último número válido', async () => {
    let ultimo
    render(<Formulario alCambiar={(f) => (ultimo = f)} />)
    await userEvent.type(screen.getByRole('combobox', { name: /Buscar elemento/ }), 'cable')
    await userEvent.click(await screen.findByRole('option', { name: /Cable/ }))
    await userEvent.type(screen.getByLabelText('Cantidad'), '1,234')
    await userEvent.click(screen.getByRole('button', { name: /Agregar/ }))
    expect(screen.getByRole('alert')).toHaveTextContent('no es válida')
    expect(ultimo.elementos).toEqual([])
    await userEvent.type(screen.getByLabelText('Cantidad'), '{backspace}')
    await userEvent.click(screen.getByRole('button', { name: /Agregar/ }))
    expect(ultimo.elementos[0].cantidad).toBe(1.23)
  })

  it('no deja pasar más de lo que guarda la base', async () => {
    let ultimo
    render(<Formulario alCambiar={(f) => (ultimo = f)} />)
    await agregar('cable', 'Cable', '99999999999')
    expect(screen.getByRole('alert')).toHaveTextContent('demasiado grande')
    expect(ultimo.elementos).toEqual([])
  })
})
