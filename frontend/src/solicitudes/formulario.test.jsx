import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { describe, expect, it } from 'vitest'
import InfoGeneral from './InfoGeneral.jsx'
import { aPayload, clienteDe, guardarEnCurso, leerEnCurso, solicitudVacia } from './formulario.js'

const PROYECTOS = [
  { id: 7, nombre: 'Subestación Norte', codigo: 'P-10', cliente: 1, cliente_nombre: 'Energía Demo' },
  { id: 8, nombre: 'Oficinas Centro', codigo: '', cliente: 2, cliente_nombre: 'Oficinas Demo' },
]

function Formulario({ inicial = solicitudVacia(), proyectos = PROYECTOS, online = true, alCambiar = () => {} }) {
  const [form, setForm] = useState(inicial)
  alCambiar(form)
  return (
    <InfoGeneral
      form={form}
      cambiar={(p) => setForm((f) => ({ ...f, ...p }))}
      proyectos={proyectos}
      solicitante="Oscar Operativo"
      online={online}
    />
  )
}

describe('Información general de la solicitud (#28)', () => {
  it('fecha, hora y solicitante automáticos; el cliente se llena al elegir el proyecto', async () => {
    let ultimo
    render(<Formulario alCambiar={(f) => (ultimo = f)} />)
    expect(screen.getByText('Oscar Operativo')).toBeInTheDocument()
    expect(screen.getByTestId('fecha-solicitud').textContent).toMatch(/\d/)
    expect(screen.getByTestId('cliente')).toHaveTextContent('Se llena al elegir el proyecto')
    await userEvent.type(screen.getByRole('combobox', { name: /Proyecto/ }), 'p-10')
    await userEvent.click(await screen.findByRole('option', { name: /Subestación Norte/ }))
    expect(screen.getByTestId('cliente')).toHaveTextContent('Energía Demo')
    expect(ultimo.proyecto).toBe(7)
  })

  it('el proyecto no admite valores nuevos y dice quién lo crea', async () => {
    let ultimo
    render(<Formulario alCambiar={(f) => (ultimo = f)} />)
    const campo = screen.getByRole('combobox', { name: /Proyecto/ })
    await userEvent.type(campo, 'Obra que no existe')
    expect(screen.queryAllByRole('option')).toHaveLength(0)
    await userEvent.tab()
    expect(ultimo.proyecto).toBeNull()
    expect(screen.getByText(/La líder de servicios o el administrador lo crea en Gestión/)).toBeInTheDocument()
  })

  it('sin señal y sin la lista en el celular lo explica', () => {
    render(<Formulario proyectos={[]} online={false} />)
    expect(screen.getByText(/Sin señal y sin la lista de proyectos/)).toBeInTheDocument()
  })

  it('número de servicio y de cotización: enteros con puntos de miles; el de servicio destacado', async () => {
    let ultimo
    render(<Formulario alCambiar={(f) => (ultimo = f)} />)
    const servicio = screen.getByLabelText('Número de servicio')
    await userEvent.type(servicio, '1234567')
    expect(servicio).toHaveValue('1.234.567')
    expect(servicio).toHaveClass('campo-destacado')
    await userEvent.type(screen.getByLabelText('Número de cotización interna'), '9876')
    expect([ultimo.numero_servicio, ultimo.numero_cotizacion_interna]).toEqual([1234567, 9876])
  })

  it('cuatro casillas independientes, sin campo de valor', async () => {
    let ultimo
    render(<Formulario alCambiar={(f) => (ultimo = f)} />)
    await userEvent.click(screen.getByLabelText('Herramientas'))
    await userEvent.click(screen.getByLabelText('Cotización'))
    expect([
      ultimo.tipo_material,
      ultimo.tipo_herramientas,
      ultimo.tipo_equipo_seguridad,
      ultimo.tipo_cotizacion,
    ]).toEqual([false, true, false, true])
    expect(screen.queryByLabelText(/valor/i)).toBeNull()
  })

  it('actividades enumeradas solas: agregar, quitar y renumerar', async () => {
    let ultimo
    render(<Formulario alCambiar={(f) => (ultimo = f)} />)
    await userEvent.type(screen.getByLabelText('Actividad 1'), 'Tender cable')
    await userEvent.click(screen.getByRole('button', { name: /Agregar actividad/ }))
    await userEvent.type(screen.getByLabelText('Actividad 2'), 'Conectar tablero')
    await userEvent.click(screen.getByRole('button', { name: /Agregar actividad/ }))
    await userEvent.type(screen.getByLabelText('Actividad 3'), 'Probar')
    await userEvent.click(screen.getByRole('button', { name: 'Quitar actividad 1' }))
    expect(screen.getByLabelText('Actividad 1')).toHaveValue('Conectar tablero')
    expect(screen.getByLabelText('Actividad 2')).toHaveValue('Probar')
    expect(ultimo.actividades).toEqual(['Conectar tablero', 'Probar'])
  })

  it('observaciones conservan todo lo escrito', async () => {
    let ultimo
    render(<Formulario alCambiar={(f) => (ultimo = f)} />)
    await userEvent.type(screen.getByLabelText('Observaciones'), 'Línea 1{enter}  Línea 2 con espacios')
    expect(ultimo.observaciones).toBe('Línea 1\n  Línea 2 con espacios')
  })
})

describe('formulario.js', () => {
  it('arma el cuerpo de la API: sin actividades vacías, cotización como texto, tipos booleanos', () => {
    const f = {
      ...solicitudVacia(new Date('2027-01-01T10:00:00Z')),
      proyecto: 7,
      fecha_requerida: '2027-02-01',
      numero_servicio: 1234,
      numero_cotizacion_interna: 55,
      tipo_material: true,
      actividades: ['  Uno ', '', '   ', 'Dos'],
      observaciones: 'tal cual\n',
    }
    const p = aPayload(f)
    expect(p).toMatchObject({
      id: f.id,
      proyecto: 7,
      fecha_requerida: '2027-02-01',
      numero_servicio: 1234,
      numero_cotizacion_interna: '55',
      tipo_material: true,
      tipo_cotizacion: false,
      actividades: ['Uno', 'Dos'],
      observaciones: 'tal cual\n',
    })
    expect(p).not.toHaveProperty('version')
    expect(aPayload(solicitudVacia()).numero_cotizacion_interna).toBe('')
  })

  it('el cliente sale del proyecto', () => {
    expect([clienteDe(8, PROYECTOS), clienteDe(99, PROYECTOS), clienteDe(null, PROYECTOS)]).toEqual([
      'Oficinas Demo',
      '',
      '',
    ])
  })

  it('lo que se está llenando se guarda por usuario en este celular', async () => {
    const f = { ...solicitudVacia(), observaciones: 'a medias' }
    await guardarEnCurso(1, f)
    expect(await leerEnCurso(1)).toEqual(f)
    expect(await leerEnCurso(2)).toBeNull()
  })
})
