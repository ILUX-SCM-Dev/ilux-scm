import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api.js'
import { borrarTodo } from '../sinconexion/almacen.js'
import { guardarEnCurso, leerEnCurso, solicitudVacia } from '../solicitudes/formulario.js'

// Guardar borrador y enviar (#31). `ejecutarAccion` es la del contexto: responde o encola (se prueba aparte)
const app = {
  user: { id: 5, nombre: 'Oscar' },
  online: true,
  maestros: {
    proyectos: [{ id: 7, nombre: 'Obra', codigo: '', cliente: 1, cliente_nombre: 'Cliente Demo' }],
    catalogo: [{ id: 1, codigo: '100', nombre: 'Cable', unidad: 'MT', tipo: 'MATERIAL', admite_decimales: true }],
  },
  ejecutarAccion: vi.fn(),
  avisar: vi.fn(),
}
vi.mock('../contexto.jsx', () => ({ useApp: () => app }))
const { default: NuevaSolicitud } = await import('./NuevaSolicitud.jsx')

const completa = () => ({
  ...solicitudVacia(),
  proyecto: 7,
  fecha_requerida: '2030-01-10',
  elementos: [{ material: 1, codigo: '100', nombre: 'Cable', unidad: 'MT', admite_decimales: true, cantidad: 3 }],
})

function montar() {
  return render(
    <MemoryRouter initialEntries={['/solicitudes/nueva']}>
      <Routes>
        <Route path="/solicitudes/nueva" element={<NuevaSolicitud />} />
        <Route path="/solicitudes" element={<p>LISTA</p>} />
      </Routes>
    </MemoryRouter>,
  )
}

describe('Nueva solicitud: guardar y enviar (#31)', () => {
  beforeEach(async () => {
    await borrarTodo()
    vi.clearAllMocks()
    app.online = true
  })

  it('guarda lo escrito en el celular y lo retoma al volver', async () => {
    const { unmount } = montar()
    await userEvent.type(await screen.findByLabelText('Observaciones'), 'Llevar escalera')
    await waitFor(async () => expect((await leerEnCurso(5))?.observaciones).toBe('Llevar escalera'))
    unmount()
    montar()
    expect(await screen.findByLabelText('Observaciones')).toHaveValue('Llevar escalera')
    expect(screen.getByText(/Cambios sin guardar/)).toBeInTheDocument()
  })

  it('guardar borrador con señal: crea y luego edita con la versión del servidor', async () => {
    await guardarEnCurso(5, completa())
    app.ejecutarAccion
      .mockResolvedValueOnce({ datos: { version: 1, numero: null, estado: 'EN_ELABORACION' } })
      .mockResolvedValueOnce({ datos: { version: 2, numero: null, estado: 'EN_ELABORACION' } })
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Guardar borrador' }))
    await waitFor(() => expect(app.ejecutarAccion).toHaveBeenCalledTimes(1))
    const crear = app.ejecutarAccion.mock.calls[0][0]
    expect([crear.tipo, crear.metodo, crear.ruta]).toEqual(['solicitud.crear', 'POST', '/solicitudes/'])
    await userEvent.type(screen.getByLabelText('Observaciones'), 'x')
    await userEvent.click(screen.getByRole('button', { name: 'Guardar borrador' }))
    await waitFor(() => expect(app.ejecutarAccion).toHaveBeenCalledTimes(2))
    const editar = app.ejecutarAccion.mock.calls[1][0]
    expect([editar.metodo, editar.datos.version, editar.datos.id]).toEqual(['PATCH', 1, undefined])
  })

  it('enviar sin lo obligatorio no manda nada y dice qué falta', async () => {
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Enviar a revisión' }))
    expect(screen.getByRole('alert')).toHaveTextContent('falta el proyecto, la fecha requerida, al menos un elemento')
    expect(app.ejecutarAccion).not.toHaveBeenCalled()
  })

  it.each(['Enviar a revisión', 'Guardar borrador'])('AUD-120: con «15943,5» no deja %s', async (boton) => {
    await guardarEnCurso(5, completa())
    montar()
    const campo = await screen.findByLabelText('Número de servicio')
    campo.scrollIntoView = vi.fn()
    await userEvent.type(campo, '15943,5')
    await userEvent.click(screen.getByRole('button', { name: boton }))
    expect(screen.getByRole('alert')).toHaveTextContent('Corrige el número que está en rojo: Número de servicio.')
    expect(campo).toHaveFocus()
    expect(campo.scrollIntoView).toHaveBeenCalledWith({ block: 'center' }) // que no lo tape la barra de botones
    expect(app.ejecutarAccion).not.toHaveBeenCalled()
  })

  it('enviar con señal: guarda, envía con la versión nueva, limpia el celular y vuelve a la lista', async () => {
    await guardarEnCurso(5, completa())
    app.ejecutarAccion
      .mockResolvedValueOnce({ datos: { version: 1, numero: null, estado: 'EN_ELABORACION' } })
      .mockResolvedValueOnce({ datos: { version: 2, numero: 'SOL-2030-0001', estado: 'EN_REVISION' } })
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Enviar a revisión' }))
    expect(await screen.findByText('LISTA')).toBeInTheDocument()
    const [crear, enviar] = app.ejecutarAccion.mock.calls.map((c) => c[0])
    expect([enviar.tipo, enviar.ruta, enviar.datos]).toEqual([
      'solicitud.enviar',
      `/solicitudes/${crear.datos.id}/enviar/`,
      { version: 1 },
    ])
    expect(app.avisar).toHaveBeenCalledWith('Solicitud SOL-2030-0001 enviada a la líder de servicios.')
    expect(await leerEnCurso(5)).toBeNull()
  })

  it('sin señal: crear y enviar quedan en la cola con las versiones que tendrán', async () => {
    app.online = false
    await guardarEnCurso(5, completa())
    app.ejecutarAccion.mockResolvedValue({ encolada: true })
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Enviar a revisión' }))
    expect(await screen.findByText('LISTA')).toBeInTheDocument()
    const [crear, enviar] = app.ejecutarAccion.mock.calls.map((c) => c[0])
    expect([crear.tipo, enviar.tipo, enviar.datos.version]).toEqual(['solicitud.crear', 'solicitud.enviar', 1])
    expect(crear.usuarioId).toBe(5)
    expect(app.avisar).toHaveBeenCalledWith(expect.stringMatching(/quedó Provisional en Pendientes/))
  })

  describe('AUD-127: un elemento a medias no sale sin avisar', () => {
    const cable2 = {
      id: 2,
      codigo: '200',
      nombre: 'Bombillo',
      unidad: 'UND',
      tipo: 'MATERIAL',
      admite_decimales: false,
    }
    beforeEach(() => (app.maestros.catalogo = [app.maestros.catalogo[0], cable2]))
    const elegir = async () => {
      await userEvent.type(await screen.findByRole('combobox', { name: /Buscar elemento/ }), 'bombillo')
      await userEvent.click(await screen.findByRole('option', { name: /Bombillo/ }))
      await userEvent.type(screen.getByLabelText('Cantidad'), '5')
    }

    it.each([
      ['Enviar a revisión', true],
      ['Enviar a revisión', false],
      ['Guardar borrador', true],
    ])('«%s» (con señal: %s) no sigue, lo dice y lleva el cursor', async (boton, online) => {
      app.online = online
      await guardarEnCurso(5, completa())
      montar()
      await elegir()
      await userEvent.click(screen.getByRole('button', { name: boton }))
      expect(screen.getByRole('alert')).toHaveTextContent('Elegiste «Bombillo» y no lo has agregado a la lista.')
      expect(screen.getByLabelText('Cantidad')).toHaveFocus()
      expect(app.ejecutarAccion).not.toHaveBeenCalled()
    })

    it('agregado desde el aviso, sale en la solicitud; nunca se agrega solo', async () => {
      await guardarEnCurso(5, completa())
      app.ejecutarAccion.mockResolvedValue({ encolada: true })
      montar()
      await elegir()
      await userEvent.click(screen.getByRole('button', { name: 'Enviar a revisión' }))
      expect(screen.queryByRole('button', { name: 'Editar Bombillo' })).toBeNull()
      await userEvent.click(screen.getByRole('button', { name: 'Agregar' }))
      expect(screen.queryByRole('alert')).toBeNull()
      await userEvent.click(screen.getByRole('button', { name: 'Enviar a revisión' }))
      expect(await screen.findByText('LISTA')).toBeInTheDocument()
      expect(app.ejecutarAccion.mock.calls[0][0].datos.elementos.map((e) => [e.material, e.cantidad])).toEqual([
        [1, '3'],
        [2, '5'],
      ])
    })

    it('«Quitarlo» lo descarta y el envío sigue con lo que está en la lista', async () => {
      await guardarEnCurso(5, completa())
      app.ejecutarAccion.mockResolvedValue({ encolada: true })
      montar()
      await elegir()
      await userEvent.click(screen.getByRole('button', { name: 'Enviar a revisión' }))
      await userEvent.click(screen.getByRole('button', { name: 'Quitarlo' }))
      await userEvent.click(screen.getByRole('button', { name: 'Enviar a revisión' }))
      expect(await screen.findByText('LISTA')).toBeInTheDocument()
      expect(app.ejecutarAccion.mock.calls[0][0].datos.elementos).toHaveLength(1)
    })

    it('una fila a medio cambiar tampoco sale; abrir «Editar» sin cambiar nada no estorba', async () => {
      await guardarEnCurso(5, completa())
      app.ejecutarAccion.mockResolvedValue({ encolada: true })
      montar()
      await userEvent.click(await screen.findByRole('button', { name: 'Editar Cable' }))
      await userEvent.clear(screen.getByLabelText('Cantidad'))
      await userEvent.type(screen.getByLabelText('Cantidad'), '2')
      await userEvent.click(screen.getByRole('button', { name: 'Enviar a revisión' }))
      expect(screen.getByRole('alert')).toHaveTextContent('Estás cambiando «Cable» y falta guardarlo.')
      expect(app.ejecutarAccion).not.toHaveBeenCalled()
      await userEvent.click(screen.getByRole('button', { name: 'Cancelar' }))
      await userEvent.click(screen.getByRole('button', { name: 'Editar Cable' }))
      await userEvent.click(screen.getByRole('button', { name: 'Enviar a revisión' }))
      expect(await screen.findByText('LISTA')).toBeInTheDocument()
    })

    it('una cantidad sin elemento también se avisa', async () => {
      await guardarEnCurso(5, completa())
      montar()
      await userEvent.type(await screen.findByLabelText('Cantidad'), '7')
      await userEvent.click(screen.getByRole('button', { name: 'Enviar a revisión' }))
      expect(screen.getByRole('alert')).toHaveTextContent('Escribiste una cantidad y falta elegir el elemento.')
      expect(screen.getByRole('combobox', { name: /Buscar elemento/ })).toHaveFocus()
    })
  })

  it('si el servidor la rechaza, se queda en pantalla con el motivo y no se borra', async () => {
    await guardarEnCurso(5, { ...completa(), version: 3, sinGuardar: false })
    app.ejecutarAccion.mockRejectedValue(new ApiError('Quita los elementos archivados', 400, 'validacion'))
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Enviar a revisión' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Quita los elementos archivados')
    expect(app.ejecutarAccion.mock.calls[0][0].datos).toEqual({ version: 3 }) // ya estaba guardada: solo envía
    expect((await leerEnCurso(5)).version).toBe(3)
  })

  it('una devuelta muestra el comentario de la líder y se reenvía', async () => {
    await guardarEnCurso(5, {
      ...completa(),
      version: 4,
      numero: 'SOL-2030-0002',
      estado: 'DEVUELTA',
      devoluciones: [{ por_nombre: 'Laura', comentario: 'Falta el tablero', fecha: '2030-01-02T15:00:00Z' }],
    })
    montar()
    // La misma caja del detalle, arriba del formulario (AUD-122)
    const motivo = await screen.findByRole('region', { name: 'Qué te pidieron corregir' })
    expect(motivo).toHaveTextContent('Falta el tablero')
    expect(motivo).toHaveTextContent('Laura la devolvió')
    expect(motivo.compareDocumentPosition(screen.getByLabelText('Observaciones'))).toBe(
      Node.DOCUMENT_POSITION_FOLLOWING,
    )
    expect(screen.getByRole('heading', { name: 'Solicitud SOL-2030-0002' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Reenviar a revisión' })).toBeInTheDocument()
  })
})

describe('limpieza después de enviar (AUD-11)', () => {
  beforeEach(async () => {
    await borrarTodo()
    vi.clearAllMocks()
    app.online = true
  })

  it('envío hecho y falla la limpieza del celular: informa el envío, no reenvía y la copia no vuelve como nueva', async () => {
    await guardarEnCurso(5, { ...completa(), version: 2, sinGuardar: false })
    app.ejecutarAccion.mockResolvedValue({ datos: { version: 3, numero: 'SOL-2030-0009', estado: 'EN_REVISION' } })
    const formulario = await import('../solicitudes/formulario.js')
    const espia = vi.spyOn(formulario, 'borrarEnCurso').mockRejectedValueOnce(new Error('IndexedDB cerrada'))
    const { unmount } = montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Enviar a revisión' }))
    expect(await screen.findByText('LISTA')).toBeInTheDocument()
    expect(app.ejecutarAccion).toHaveBeenCalledTimes(1)
    expect(app.avisar).toHaveBeenCalledWith(expect.stringMatching(/SOL-2030-0009 enviada.*No se pudo limpiar/))
    espia.mockRestore()
    expect((await leerEnCurso(5)).enviada).toBe(true)
    unmount()
    montar() // al volver al formulario no aparece la enviada como una solicitud nueva
    expect(await screen.findByRole('heading', { name: 'Nueva solicitud' })).toBeInTheDocument()
    expect(screen.getByLabelText('Observaciones')).toHaveValue('')
  })

  it('doble clic en Enviar: una sola acción', async () => {
    await guardarEnCurso(5, { ...completa(), version: 2, sinGuardar: false })
    let soltar
    app.ejecutarAccion.mockImplementation(() => new Promise((r) => (soltar = r)))
    montar()
    const boton = await screen.findByRole('button', { name: 'Enviar a revisión' })
    await userEvent.dblClick(boton)
    expect(app.ejecutarAccion).toHaveBeenCalledTimes(1)
    soltar({ encolada: true })
    expect(await screen.findByText('LISTA')).toBeInTheDocument()
  })

  it('si no se pudo guardar en la cola, no dice que se envió', async () => {
    await guardarEnCurso(5, { ...completa(), version: 2, sinGuardar: false })
    app.ejecutarAccion.mockRejectedValue(new Error('No se pudo guardar en este celular (QuotaExceededError).'))
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Enviar a revisión' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('No se pudo guardar en este celular')
    expect(app.avisar).not.toHaveBeenCalled()
    expect((await leerEnCurso(5)).version).toBe(2)
  })
})
