import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { describe, expect, it, vi } from 'vitest'
import { CampoDecimal, CampoEntero, CampoFecha, CampoSiNo, ListaBusqueda, TextoSugerencias } from './index.js'

// Envuelve un campo con estado, como lo usaría un formulario real
function Con({ Comp, inicial = null, onCambio = () => {}, ...props }) {
  const [v, setV] = useState(inicial)
  return (
    <Comp
      {...props}
      valor={v}
      onCambio={(x, ...resto) => {
        setV(x)
        onCambio(x, ...resto)
      }}
    />
  )
}

const PROYECTOS = [
  { valor: 1, etiqueta: 'Subestación Norte', detalle: 'Cliente A' },
  { valor: 2, etiqueta: 'Edificio Torre Sur', detalle: 'Cliente B' },
  { valor: 3, etiqueta: 'Planta Norte', detalle: 'Cliente A' },
]

describe('CampoEntero', () => {
  it('pone los puntos de miles mientras se escribe y entrega el número limpio', async () => {
    const onCambio = vi.fn()
    render(<Con Comp={CampoEntero} etiqueta="Número de servicio" onCambio={onCambio} />)
    const campo = screen.getByLabelText('Número de servicio')
    await userEvent.type(campo, '1234567')
    expect(campo).toHaveValue('1.234.567')
    expect(onCambio).toHaveBeenLastCalledWith(1234567)
    expect(campo).toHaveAttribute('inputmode', 'numeric')
  })

  it('ignora letras', async () => {
    render(<Con Comp={CampoEntero} etiqueta="Técnicos" />)
    await userEvent.type(screen.getByLabelText('Técnicos'), '1a2')
    expect(screen.getByLabelText('Técnicos')).toHaveValue('12')
  })

  it.each(['1,5', '1.5', '2,0'])('AUD-120: %s no se vuelve otro número; se muestra el error', async (t) => {
    const onCambio = vi.fn()
    const onValidez = vi.fn()
    render(<Con Comp={CampoEntero} etiqueta="Técnicos" onCambio={onCambio} onValidez={onValidez} />)
    const campo = screen.getByLabelText('Técnicos')
    await userEvent.type(campo, t)
    expect(campo).toHaveValue(t)
    expect(campo).toHaveAccessibleDescription('Escribe un número entero, sin decimales.')
    expect(onCambio).toHaveBeenLastCalledWith(null)
    expect(onValidez).toHaveBeenLastCalledWith(false)
  })

  it('AUD-120: los puntos de miles sirven al escribirlos, al borrar y al corregir en la mitad', async () => {
    const onCambio = vi.fn()
    render(<Con Comp={CampoEntero} etiqueta="Servicio" onCambio={onCambio} />)
    const campo = screen.getByLabelText('Servicio')
    await userEvent.type(campo, '1.500')
    expect(onCambio).toHaveBeenLastCalledWith(1500)
    await userEvent.type(campo, '{backspace}')
    expect(campo).toHaveValue('150')
    await userEvent.type(campo, '00')
    expect(campo).toHaveValue('15.000')
    await userEvent.type(campo, '9', { initialSelectionStart: 1, initialSelectionEnd: 1 })
    expect(onCambio).toHaveBeenLastCalledWith(195000)
    await userEvent.clear(campo)
    expect(onCambio).toHaveBeenLastCalledWith(null)
    await userEvent.type(campo, '1,5{backspace}{backspace}')
    expect(campo).toHaveValue('1')
    expect(campo).not.toHaveAttribute('aria-invalid')
  })

  it('destacado: rojo y negrita (clase propia)', () => {
    render(<Con Comp={CampoEntero} etiqueta="Servicio" inicial={5} destacado />)
    expect(screen.getByLabelText('Servicio')).toHaveClass('campo-destacado')
  })

  it('avisa si se sale del rango y lo liga al campo para el lector de pantalla', async () => {
    render(<Con Comp={CampoEntero} etiqueta="Técnicos" max={10} />)
    const campo = screen.getByLabelText('Técnicos')
    await userEvent.type(campo, '25')
    expect(campo).toHaveAttribute('aria-invalid', 'true')
    expect(campo).toHaveAccessibleDescription(/10 o menos/)
  })
})

describe('CampoDecimal', () => {
  it('acepta coma y entrega número', async () => {
    const onCambio = vi.fn()
    render(<Con Comp={CampoDecimal} etiqueta="Horas" onCambio={onCambio} />)
    await userEvent.type(screen.getByLabelText('Horas'), '1,5')
    expect(onCambio).toHaveBeenLastCalledWith(1.5)
  })

  it('marca error con más de dos decimales', async () => {
    render(<Con Comp={CampoDecimal} etiqueta="Horas" />)
    const campo = screen.getByLabelText('Horas')
    await userEvent.type(campo, '1,555')
    expect(campo).toHaveAttribute('aria-invalid', 'true')
  })

  it('muestra el valor inicial con coma', () => {
    render(<Con Comp={CampoDecimal} etiqueta="Horas" inicial={2.5} />)
    expect(screen.getByLabelText('Horas')).toHaveValue('2,5')
  })
})

describe('CampoSiNo', () => {
  it('es un grupo de radios con nombre y se elige con clic', async () => {
    const onCambio = vi.fn()
    render(<Con Comp={CampoSiNo} etiqueta="¿Viáticos?" onCambio={onCambio} />)
    expect(screen.getByRole('group', { name: '¿Viáticos?' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('radio', { name: 'No' }))
    expect(onCambio).toHaveBeenLastCalledWith(false)
    expect(screen.getByRole('radio', { name: 'No' })).toBeChecked()
  })

  it('se maneja con flechas', async () => {
    const onCambio = vi.fn()
    render(<Con Comp={CampoSiNo} etiqueta="¿Vehículo?" inicial={true} onCambio={onCambio} />)
    screen.getByRole('radio', { name: 'Sí' }).focus()
    await userEvent.keyboard('{ArrowRight}')
    expect(onCambio).toHaveBeenLastCalledWith(false)
  })
})

describe('CampoFecha', () => {
  it('entrega AAAA-MM-DD y null al borrar', async () => {
    const onCambio = vi.fn()
    render(<Con Comp={CampoFecha} etiqueta="Fecha requerida" onCambio={onCambio} />)
    const campo = screen.getByLabelText('Fecha requerida')
    await userEvent.type(campo, '2027-01-20')
    expect(onCambio).toHaveBeenLastCalledWith('2027-01-20')
    await userEvent.clear(campo)
    expect(onCambio).toHaveBeenLastCalledWith(null)
  })

  it('avisa si es anterior al mínimo', () => {
    render(<Con Comp={CampoFecha} etiqueta="Fecha" inicial="2027-01-01" min="2027-01-10" />)
    expect(screen.getByLabelText('Fecha')).toHaveAccessibleDescription(/anterior/)
  })
})

describe('ListaBusqueda (sin valores nuevos, D21)', () => {
  it('no muestra nada con menos de 2 letras y filtra sin tildes', async () => {
    render(<Con Comp={ListaBusqueda} etiqueta="Proyecto" opciones={PROYECTOS} />)
    const campo = screen.getByRole('combobox', { name: 'Proyecto' })
    await userEvent.type(campo, 'n')
    expect(screen.queryAllByRole('option')).toHaveLength(0)
    expect(screen.getByRole('status')).toHaveTextContent('al menos 2 letras')
    await userEvent.type(campo, 'orte')
    expect(screen.getAllByRole('option').map((o) => o.textContent)).toEqual([
      'Subestación NorteCliente A',
      'Planta NorteCliente A',
    ])
  })

  it('se elige con flechas y Enter', async () => {
    const onCambio = vi.fn()
    render(<Con Comp={ListaBusqueda} etiqueta="Proyecto" opciones={PROYECTOS} onCambio={onCambio} />)
    const campo = screen.getByRole('combobox', { name: 'Proyecto' })
    await userEvent.type(campo, 'norte{ArrowDown}{ArrowDown}')
    expect(campo).toHaveAttribute('aria-activedescendant', screen.getAllByRole('option')[1].id)
    await userEvent.keyboard('{Enter}')
    expect(onCambio).toHaveBeenLastCalledWith(3, PROYECTOS[2])
    expect(campo).toHaveValue('Planta Norte')
    expect(campo).toHaveAttribute('aria-expanded', 'false')
  })

  it('se elige con el dedo o el mouse', async () => {
    const onCambio = vi.fn()
    render(<Con Comp={ListaBusqueda} etiqueta="Proyecto" opciones={PROYECTOS} onCambio={onCambio} />)
    await userEvent.type(screen.getByRole('combobox'), 'torre')
    await userEvent.click(screen.getByRole('option', { name: /Torre Sur/ }))
    expect(onCambio).toHaveBeenLastCalledWith(2, PROYECTOS[1])
  })

  it('lo escrito sin elegir se descarta al salir', async () => {
    const onCambio = vi.fn()
    render(<Con Comp={ListaBusqueda} etiqueta="Proyecto" opciones={PROYECTOS} inicial={1} onCambio={onCambio} />)
    const campo = screen.getByRole('combobox')
    expect(campo).toHaveValue('Subestación Norte')
    await userEvent.clear(campo)
    await userEvent.type(campo, 'Proyecto inventado')
    await userEvent.tab()
    expect(campo).toHaveValue('Subestación Norte')
    expect(onCambio).not.toHaveBeenCalled()
  })

  it('se puede quitar la selección', async () => {
    const onCambio = vi.fn()
    render(<Con Comp={ListaBusqueda} etiqueta="Proyecto" opciones={PROYECTOS} inicial={1} onCambio={onCambio} />)
    await userEvent.click(screen.getByRole('button', { name: 'Quitar selección' }))
    expect(onCambio).toHaveBeenLastCalledWith(null, null)
    expect(screen.getByRole('combobox')).toHaveValue('')
  })

  it('busca en el servidor y, sin señal, en la copia local', async () => {
    const buscar = vi.fn().mockRejectedValue(new TypeError('Failed to fetch'))
    render(<Con Comp={ListaBusqueda} etiqueta="Proyecto" opciones={PROYECTOS} buscar={buscar} />)
    await userEvent.type(screen.getByRole('combobox'), 'torre')
    await waitFor(() => expect(buscar).toHaveBeenCalledWith('torre'))
    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('copia del celular'))
    expect(screen.getAllByRole('option')).toHaveLength(1)
  })
})

describe('TextoSugerencias (texto libre, D15)', () => {
  it('acepta un nombre nuevo', async () => {
    const onCambio = vi.fn()
    render(
      <Con Comp={TextoSugerencias} etiqueta="Conductor" inicial="" sugerencias={['Juan Pérez']} onCambio={onCambio} />,
    )
    await userEvent.type(screen.getByRole('combobox', { name: 'Conductor' }), 'Carlos Ruiz')
    await userEvent.tab()
    expect(onCambio).toHaveBeenLastCalledWith('Carlos Ruiz')
  })

  it('sugiere los ya usados y limpia espacios al salir', async () => {
    const onCambio = vi.fn()
    render(
      <Con
        Comp={TextoSugerencias}
        etiqueta="Conductor"
        inicial=""
        sugerencias={['Juan Pérez', 'Juana Ríos', 'Pedro Gómez']}
        onCambio={onCambio}
      />,
    )
    const campo = screen.getByRole('combobox')
    await userEvent.type(campo, 'jua')
    expect(screen.getAllByRole('option')).toHaveLength(2)
    await userEvent.click(screen.getByRole('option', { name: 'Juana Ríos' }))
    expect(campo).toHaveValue('Juana Ríos')
    await userEvent.clear(campo)
    await userEvent.type(campo, '  Ana   Mora ')
    await userEvent.tab()
    expect(campo).toHaveValue('Ana Mora')
  })
})
