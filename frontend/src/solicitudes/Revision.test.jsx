import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api.js'
import { borrarTodo, leerDato } from '../sinconexion/almacen.js'
import { valorTexto } from './revisionDatos.js'

// El recuadro de firma necesita un canvas real: aquí se simula con un trazo o sin él
const firma = vi.hoisted(() => ({ vacia: false }))
vi.mock('signature_pad', () => ({
  default: class {
    addEventListener() {}
    off() {}
    clear() {}
    isEmpty() {
      return firma.vacia
    }
    toData() {
      return []
    }
    fromData() {}
    toDataURL() {
      return 'data:image/png;base64,FIRMA'
    }
  },
}))

// jsdom no dibuja: el recuadro de firma pide un contexto 2D que aquí no existe
HTMLCanvasElement.prototype.getContext = () => null

const permisos = new Set(['solicitud.ver_todas', 'bitacora.ver'])
const app = {
  user: { id: 9, nombre: 'Laura' },
  online: true,
  maestros: { catalogo: [{ id: 1, codigo: '100', nombre: 'Cable', unidad: 'MT', admite_decimales: true }] },
  avisar: vi.fn(),
  puede: (p) => permisos.has(p),
}
vi.mock('../contexto.jsx', () => ({ useApp: () => app }))
const { api } = vi.hoisted(() => ({ api: { get: vi.fn(), post: vi.fn(), patch: vi.fn() } }))
vi.mock('../api.js', async (orig) => ({
  ...(await orig()),
  api,
  blobUrl: vi.fn(async () => 'blob:firma'),
  descargar: vi.fn(async () => {}),
}))
const { default: DetalleSolicitud } = await import('../paginas/DetalleSolicitud.jsx')

const sol = (extra = {}) => ({
  id: 'u1',
  numero: 'SOL-2030-0001',
  numero_mostrado: 'SOL-2030-0001',
  estado: 'EN_REVISION',
  estado_nombre: 'En revisión',
  solicitante: 5,
  solicitante_nombre: 'Oscar',
  proyecto: 7,
  proyecto_nombre: 'Obra norte',
  creada_en: '2030-01-01T10:00:00Z',
  fecha_requerida: '2030-01-10',
  tipo_material: true,
  tipo_cotizacion: false,
  elementos: [{ id: 1, material: 1, codigo: '100', nombre: 'Cable', unidad: 'MT', cantidad: '3.00' }],
  actividades: ['Tender cable'],
  observaciones: '',
  tecnicos: 1,
  devoluciones: [],
  autorizaciones: [],
  aprobacion_cliente: null,
  acciones: ['editar', 'devolver', 'aprobar_revision', 'cancelar'],
  version: 3,
  ...extra,
})

function rutas(det, historial = []) {
  api.get.mockImplementation(async (p) => (p.endsWith('/historial/') ? historial : det))
}
const montar = () =>
  render(
    <MemoryRouter initialEntries={['/solicitudes/u1']}>
      <Routes>
        <Route path="/solicitudes/:id" element={<DetalleSolicitud />} />
      </Routes>
    </MemoryRouter>,
  )

describe('Revisión de la líder (#34)', () => {
  beforeEach(async () => {
    await borrarTodo()
    vi.clearAllMocks()
    app.online = true
    firma.vacia = false
  })

  it('devuelve con motivo obligatorio y la versión que estaba viendo', async () => {
    rutas(sol())
    api.post.mockResolvedValue(
      sol({ estado: 'DEVUELTA', estado_nombre: 'Devuelta para corrección', acciones: [], version: 4 }),
    )
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Devolver para corrección' }))
    const d = screen.getByRole('dialog')
    await userEvent.click(within(d).getByRole('button', { name: 'Devolver' }))
    expect(within(d).getByRole('alert')).toHaveTextContent('Escribe el motivo')
    expect(api.post).not.toHaveBeenCalled()
    await userEvent.type(within(d).getByLabelText('Motivo'), 'Falta el tablero')
    await userEvent.click(within(d).getByRole('button', { name: 'Devolver' }))
    expect(api.post).toHaveBeenCalledWith('/solicitudes/u1/devolver/', { comentario: 'Falta el tablero', version: 3 })
    expect(await screen.findByText('Devuelta para corrección')).toBeInTheDocument()
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    // La copia sin señal queda al día
    expect(await leerDato('solicitud_9_u1')).toMatchObject({ estado: 'DEVUELTA', version: 4 })
  })

  it('AUD-120: con «1,5» técnicos no guarda; dice cuál corregir', async () => {
    rutas(sol())
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Modificar' }))
    const tecnicos = screen.getByLabelText('Número de técnicos')
    await userEvent.clear(tecnicos)
    await userEvent.type(tecnicos, '1,5')
    await userEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    expect(screen.getByRole('alert')).toHaveTextContent('Corrige el número que está en rojo: Número de técnicos.')
    expect(tecnicos).toHaveFocus()
    expect(api.patch).not.toHaveBeenCalled()
  })

  it('AUD-127: una fila a medio cambiar no se guarda sin avisar', async () => {
    rutas(sol())
    api.patch.mockResolvedValue(sol({ version: 4 }))
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Modificar' }))
    await userEvent.click(screen.getByRole('button', { name: 'Editar Cable' }))
    await userEvent.clear(screen.getByLabelText('Cantidad'))
    await userEvent.type(screen.getByLabelText('Cantidad'), '2')
    await userEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    expect(screen.getByRole('alert')).toHaveTextContent('Estás cambiando «Cable» y falta guardarlo.')
    expect(api.patch).not.toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button', { name: 'Cambiar en la lista' }))
    await userEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    await waitFor(() => expect(api.patch).toHaveBeenCalled())
    expect(api.patch.mock.calls[0][1].elementos).toEqual([{ material: 1, cantidad: '2', observacion: '' }])
  })

  it('modifica solo los campos de la revisión, con la versión', async () => {
    rutas(sol())
    api.patch.mockResolvedValue(sol({ tecnicos: 2, version: 4 }))
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Modificar' }))
    const tecnicos = screen.getByLabelText('Número de técnicos')
    await userEvent.clear(tecnicos)
    await userEvent.type(tecnicos, '2')
    await userEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    await waitFor(() => expect(api.patch).toHaveBeenCalled())
    const [ruta, cuerpo] = api.patch.mock.calls[0]
    expect(ruta).toBe('/solicitudes/u1/')
    expect(cuerpo).toMatchObject({ version: 3, tecnicos: 2, actividades: ['Tender cable'] })
    expect(cuerpo.elementos).toEqual([{ material: 1, cantidad: '3', observacion: '' }])
    expect(cuerpo).not.toHaveProperty('proyecto')
    expect(cuerpo).not.toHaveProperty('numero_servicio')
    expect(cuerpo).not.toHaveProperty('tipo_cotizacion')
    expect(await screen.findByRole('button', { name: 'Modificar' })).toBeInTheDocument()
  })

  it('si alguien la cambió antes (409) no cierra nada: avisa y la persona elige ver la versión actual', async () => {
    rutas(sol())
    api.post.mockRejectedValue(new ApiError('Versión vieja', 409, 'version'))
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Devolver para corrección' }))
    await userEvent.type(screen.getByLabelText('Motivo'), 'x')
    await userEvent.click(screen.getByRole('button', { name: 'Devolver' }))
    expect(await screen.findByText(/La solicitud cambió mientras tenías esto abierto/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Devolver' })).toBeDisabled()
    expect(screen.getByLabelText('Motivo')).toHaveValue('x') // lo escrito sigue ahí
    expect(api.post).toHaveBeenCalledTimes(1) // sin reintento con otra versión
    await userEvent.click(screen.getByRole('button', { name: 'Cerrar y revisar la versión actual' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    await waitFor(() => expect(api.get.mock.calls.filter(([p]) => p === '/solicitudes/u1/').length).toBe(2))
  })

  it('sin señal los botones de revisión quedan deshabilitados (D11)', async () => {
    app.online = false
    rutas(sol())
    montar()
    expect(await screen.findByText(/necesitan señal/)).toBeInTheDocument()
    for (const n of ['Modificar', 'Devolver para corrección', 'Aprobar'])
      expect(screen.getByRole('button', { name: n })).toBeDisabled()
  })

  it('muestra los cambios de la bitácora con el valor anterior y el nuevo', async () => {
    rutas(sol(), [
      {
        fecha: '2030-01-02T10:00:00Z',
        usuario_nombre: 'Laura',
        accion: 'MODIFICAR',
        accion_nombre: 'Modificó',
        cambios: { elementos: [['100 × 3'], ['100 × 5']], tecnicos: [1, 2] },
        detalle: '',
      },
    ])
    montar()
    expect(await screen.findByText('Cambios registrados')).toBeInTheDocument()
    expect(screen.getByText(/100 × 3 → 100 × 5/)).toBeInTheDocument()
    expect(screen.getByText(/1 → 2/)).toBeInTheDocument()
  })

  it('sin permiso de bitácora no pide el historial', async () => {
    permisos.delete('bitacora.ver')
    rutas(sol({ acciones: [] }))
    montar()
    await screen.findByRole('heading', { name: 'Solicitud SOL-2030-0001' })
    expect(api.get).not.toHaveBeenCalledWith('/solicitudes/u1/historial/')
    expect(screen.queryByRole('button', { name: 'Devolver para corrección' })).not.toBeInTheDocument()
    permisos.add('bitacora.ver')
  })

  it('valorTexto', () => {
    expect([null, true, false, [], ['a', 'b'], 3].map(valorTexto)).toEqual(['—', 'Sí', 'No', '—', 'a, b', '3'])
  })
})

describe('Aprobación y firma (#35)', () => {
  beforeEach(async () => {
    await borrarTodo()
    vi.clearAllMocks()
    app.online = true
    firma.vacia = false
  })

  it('aprobar y firmar manda la firma; aprobar sin firmar no', async () => {
    rutas(sol())
    api.post.mockResolvedValue(sol({ estado: 'AUTORIZADA', estado_nombre: 'Autorizada para almacén', acciones: [] }))
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Aprobar' }))
    const d = screen.getByRole('dialog')
    expect(within(d).getByText(/a nombre de Laura/)).toBeInTheDocument()
    await userEvent.click(within(d).getByRole('button', { name: 'Aprobar y firmar' }))
    expect(api.post).toHaveBeenCalledWith('/solicitudes/u1/aprobar-revision/', {
      version: 3,
      firma: 'data:image/png;base64,FIRMA',
    })
    expect(await screen.findByText('Autorizada para almacén')).toBeInTheDocument()
  })

  it('sin trazo no deja aprobar y firmar; sí aprobar sin firmar', async () => {
    firma.vacia = true
    rutas(sol())
    api.post.mockResolvedValue(sol({ estado: 'PENDIENTE_AUTORIZACION', estado_nombre: 'Pendiente', acciones: [] }))
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Aprobar' }))
    await userEvent.click(screen.getByRole('button', { name: 'Aprobar y firmar' }))
    expect(screen.getByRole('alert')).toHaveTextContent('Falta tu firma: dibújala en el recuadro.')
    expect(api.post).not.toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button', { name: 'Aprobar sin firmar' }))
    expect(api.post).toHaveBeenCalledWith('/solicitudes/u1/aprobar-revision/', { version: 3 })
    // AUD-114: la confirmación dice en qué quedó y qué falta, y el detalle lo repite bajo el estado
    const falta = 'Falta la firma de la líder o de la directora. Almacén la verá cuando esté firmada.'
    expect(app.avisar).toHaveBeenCalledWith(`La solicitud SOL-2030-0001 quedó en «Pendiente». ${falta}`, 'ok')
    expect(await screen.findByText(new RegExp(falta))).toHaveTextContent(/^Qué sigue: /)
  })

  it('con Cotización avisa que falta la aprobación del cliente y la marca con nota', async () => {
    rutas(sol({ tipo_cotizacion: true }))
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Aprobar' }))
    expect(screen.getByText('Aprobar y firmar:').closest('li')).toHaveTextContent('falta la aprobación del cliente')
    await userEvent.click(screen.getByRole('button', { name: 'Cancelar' }))

    rutas(
      sol({
        tipo_cotizacion: true,
        estado: 'PENDIENTE_APROBACION_CLIENTE',
        acciones: ['aprobacion_cliente'],
        autorizaciones: [
          { tipo: 'LIDER', tipo_nombre: 'Líder', usuario_nombre: 'Laura', fecha: '2030-01-02T10:00:00Z' },
        ],
      }),
    )
    api.post.mockResolvedValue(sol({ estado: 'AUTORIZADA', estado_nombre: 'Autorizada para almacén', acciones: [] }))
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Marcar aprobación del cliente' }))
    expect(screen.getByText(/Ya tiene firma: queda autorizada/)).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText('Nota (opcional)'), 'Correo del 3 de enero')
    await userEvent.click(screen.getByRole('button', { name: 'Marcar aprobada' }))
    expect(api.post).toHaveBeenCalledWith('/solicitudes/u1/aprobacion-cliente/', {
      nota: 'Correo del 3 de enero',
      version: 3,
    })
  })

  it('el director firma una pendiente de autorización', async () => {
    rutas(sol({ estado: 'PENDIENTE_AUTORIZACION', acciones: ['firmar'] }))
    api.post.mockResolvedValue(sol({ estado: 'AUTORIZADA', estado_nombre: 'Autorizada para almacén', acciones: [] }))
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Firmar autorización' }))
    await userEvent.click(screen.getByRole('button', { name: 'Firmar y autorizar' }))
    expect(api.post).toHaveBeenCalledWith('/solicitudes/u1/firmar/', {
      version: 3,
      firma: 'data:image/png;base64,FIRMA',
    })
  })

  it('la imagen de la firma solo se pide cuando la API manda firma_url (D1)', async () => {
    const { blobUrl } = await import('../api.js')
    const aut = { tipo: 'DIRECTOR', tipo_nombre: 'Director', usuario_nombre: 'Diana', fecha: '2030-01-02T10:00:00Z' }
    rutas(sol({ estado: 'AUTORIZADA', acciones: [], autorizaciones: [aut] }))
    const { unmount } = montar()
    expect(await screen.findByText(/Firmada por Diana/)).toBeInTheDocument()
    expect(blobUrl).not.toHaveBeenCalled()
    unmount()
    rutas(
      sol({
        estado: 'AUTORIZADA',
        acciones: [],
        autorizaciones: [{ ...aut, firma_url: '/api/solicitudes/u1/firmas/4/' }],
      }),
    )
    montar()
    expect(await screen.findByAltText('Firma de Diana')).toHaveAttribute('src', 'blob:firma')
    expect(blobUrl).toHaveBeenCalledWith('/solicitudes/u1/firmas/4/')
  })
})

describe('Cancelar (#36) y documentos (#37)', () => {
  beforeEach(async () => {
    await borrarTodo()
    vi.clearAllMocks()
    app.online = true
  })

  it('cancela con motivo obligatorio y queda visible como Cancelada', async () => {
    rutas(sol({ estado: 'AUTORIZADA', acciones: ['cancelar'] }))
    api.post.mockResolvedValue(
      sol({
        estado: 'CANCELADA',
        estado_nombre: 'Cancelada',
        motivo_cancelacion: 'El cliente suspendió',
        acciones: [],
      }),
    )
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Cancelar solicitud' }))
    const d = screen.getByRole('dialog')
    expect(within(d).getByText(/Se avisa a almacén/)).toBeInTheDocument()
    await userEvent.click(within(d).getByRole('button', { name: 'Cancelar la solicitud' }))
    expect(within(d).getByRole('alert')).toHaveTextContent('Escribe el motivo')
    await userEvent.type(within(d).getByLabelText('Motivo'), 'El cliente suspendió')
    await userEvent.click(within(d).getByRole('button', { name: 'Cancelar la solicitud' }))
    expect(api.post).toHaveBeenCalledWith('/solicitudes/u1/cancelar/', { motivo: 'El cliente suspendió', version: 3 })
    expect(await screen.findByText('Cancelada: «El cliente suspendió»')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Cancelar solicitud' })).not.toBeInTheDocument()
  })

  it('descarga el PDF y el Excel con el número oficial', async () => {
    const { descargar } = await import('../api.js')
    rutas(sol({ acciones: [] }))
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'PDF de la solicitud' }))
    expect(descargar).toHaveBeenCalledWith('/solicitudes/u1/pdf/', 'Solicitud_SOL-2030-0001.pdf')
    await userEvent.click(screen.getByRole('button', { name: 'Excel de la solicitud' }))
    expect(descargar).toHaveBeenCalledWith('/solicitudes/u1/excel/', 'Solicitud_SOL-2030-0001.xlsx')
  })

  it('sin número oficial no hay documento; sin señal los botones se deshabilitan', async () => {
    rutas(sol({ numero: null, numero_mostrado: 'Provisional u1', acciones: [] }))
    const { unmount } = montar()
    await screen.findByRole('heading', { name: 'Solicitud Provisional u1' })
    expect(screen.queryByRole('button', { name: 'PDF de la solicitud' })).not.toBeInTheDocument()
    unmount()
    app.online = false
    rutas(sol({ acciones: [] }))
    montar()
    expect(await screen.findByRole('button', { name: 'PDF de la solicitud' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Excel de la solicitud' })).toBeDisabled()
  })
})

const aviso = () =>
  window.dispatchEvent(new CustomEvent('ilux:aviso', { detail: { tipo: 'solicitud.cambio', id: 'u1' } }))

describe('AUD-15 / AUD-20: cambios en vivo y conflictos', () => {
  beforeEach(async () => {
    await borrarTodo()
    vi.clearAllMocks()
    app.online = true
    firma.vacia = false
  })

  it('con el formulario abierto llega la versión 4 en vivo: avisa y al guardar manda la 3 que vio', async () => {
    rutas(sol())
    api.patch.mockRejectedValue(new ApiError('Versión vieja', 409, 'version'))
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Modificar' }))
    const tecnicos = screen.getByLabelText('Número de técnicos')
    await userEvent.clear(tecnicos)
    await userEvent.type(tecnicos, '2')
    rutas(sol({ version: 4, observaciones: 'otra persona' }))
    aviso()
    expect(await screen.findByText(/Otra persona cambió esta solicitud mientras editabas/)).toBeInTheDocument()
    expect(screen.getByLabelText('Número de técnicos')).toHaveValue('2') // lo escrito sigue
    await userEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    await waitFor(() => expect(api.patch).toHaveBeenCalled())
    expect(api.patch.mock.calls[0][1].version).toBe(3) // nunca datos viejos con la versión nueva
  })

  it('conflicto al guardar: compara, conserva y lleva solo mis cambios a la versión actual', async () => {
    rutas(sol())
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Modificar' }))
    const tecnicos = screen.getByLabelText('Número de técnicos')
    await userEvent.clear(tecnicos)
    await userEvent.type(tecnicos, '2')
    // Otra persona cambió las cantidades y guardó antes
    const otra = sol({
      version: 4,
      elementos: [{ id: 1, material: 1, codigo: '100', nombre: 'Cable', unidad: 'MT', cantidad: '9.00' }],
    })
    rutas(otra)
    api.patch.mockRejectedValueOnce(new ApiError('Versión vieja', 409, 'version'))
    await userEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    const choque = await screen.findByRole('alert', { name: /otra persona cambió la solicitud antes/ })
    expect(choque).toHaveTextContent('Tú cambiaste: Técnicos')
    expect(choque).toHaveTextContent('La otra persona cambió: Elementos')
    expect(screen.getByRole('button', { name: 'Guardar cambios' })).toBeDisabled()
    await userEvent.click(within(choque).getByRole('button', { name: 'Llevar mis cambios a la versión actual' }))
    api.patch.mockResolvedValueOnce(sol({ version: 5, tecnicos: 2 }))
    await userEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    await waitFor(() => expect(api.patch).toHaveBeenCalledTimes(2))
    const cuerpo = api.patch.mock.calls[1][1]
    expect(cuerpo.version).toBe(4)
    expect(cuerpo.tecnicos).toBe(2) // lo mío
    expect(cuerpo.elementos).toEqual([{ material: 1, cantidad: '9', observacion: '' }]) // lo de la otra persona
  })

  it('AUD-32: lo que edito después de ver el conflicto también se lleva (no una lista vieja de campos)', async () => {
    rutas(sol())
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Modificar' }))
    const tecnicos = screen.getByLabelText('Número de técnicos')
    await userEvent.clear(tecnicos)
    await userEvent.type(tecnicos, '2')
    rutas(sol({ version: 4, observaciones: 'otra persona' }))
    api.patch.mockRejectedValueOnce(new ApiError('Versión vieja', 409, 'version'))
    await userEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    const choque = await screen.findByRole('alert', { name: /otra persona cambió la solicitud antes/ })
    expect(choque).toHaveTextContent('Tú cambiaste: Técnicos.')
    // Con el aviso a la vista sigue editando: cambia la fecha
    fireEvent.change(screen.getByLabelText('Fecha requerida'), { target: { value: '2030-02-20' } })
    expect(choque).toHaveTextContent(/Tú cambiaste: .*Fecha/)
    await userEvent.click(within(choque).getByRole('button', { name: 'Llevar mis cambios a la versión actual' }))
    expect(screen.getByLabelText('Fecha requerida')).toHaveValue('2030-02-20')
    api.patch.mockResolvedValueOnce(sol({ version: 5 }))
    await userEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    await waitFor(() => expect(api.patch).toHaveBeenCalledTimes(2))
    const cuerpo = api.patch.mock.calls[1][1]
    expect([cuerpo.version, cuerpo.tecnicos, cuerpo.fecha_requerida]).toEqual([4, 2, '2030-02-20'])
  })

  it('conflicto: descartar mis cambios muestra la versión actual', async () => {
    rutas(sol())
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Modificar' }))
    rutas(sol({ version: 4, tecnicos: 7 }))
    api.patch.mockRejectedValueOnce(new ApiError('Versión vieja', 409, 'version'))
    await userEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    const descartar = await screen.findByRole('button', { name: 'Descartar mis cambios y ver la versión actual' })
    // #158: al descartar se cierra el formulario y se vuelve a pedir la solicitud; mientras llega se ve la anterior.
    // La respuesta se retiene para pasar siempre por ese momento y no solo cuando la máquina va lenta
    let llega
    const recarga = new Promise((r) => (llega = () => r(sol({ version: 4, tecnicos: 7 }))))
    api.get.mockImplementation((p) => (p.endsWith('/historial/') ? Promise.resolve([]) : recarga))
    await userEvent.click(descartar)
    expect(await screen.findByRole('button', { name: 'Modificar' })).toBeInTheDocument()
    expect(screen.queryByText('7')).not.toBeInTheDocument()
    llega()
    expect(await screen.findByText('7')).toBeInTheDocument()
  })

  it('con el diálogo de firma abierto cambia la solicitud: no deja firmar', async () => {
    rutas(sol())
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Aprobar' }))
    rutas(sol({ version: 4, tecnicos: 9 }))
    aviso()
    const d = screen.getByRole('dialog')
    expect(await within(d).findByText(/versión 3 → 4/)).toBeInTheDocument()
    expect(within(d).getByRole('button', { name: 'Aprobar y firmar' })).toBeDisabled()
    expect(within(d).getByRole('button', { name: 'Aprobar sin firmar' })).toBeDisabled()
    expect(api.post).not.toHaveBeenCalled()
  })

  it('con el formulario abierto no se puede aprobar ni devolver', async () => {
    rutas(sol())
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Modificar' }))
    expect(screen.getByRole('button', { name: 'Aprobar' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Devolver para corrección' })).toBeDisabled()
    expect(screen.getByText(/Guarda o descarta los cambios antes/)).toBeInTheDocument()
  })

  it('una respuesta vieja que llega tarde no reemplaza una versión más nueva', async () => {
    let soltar
    let llamadas = 0
    api.get.mockImplementation(async (p) => {
      if (p.endsWith('/historial/')) return []
      llamadas += 1
      if (llamadas === 2) return new Promise((r) => (soltar = () => r(sol({ version: 4, tecnicos: 4 }))))
      return llamadas === 1 ? sol() : sol({ version: 5, tecnicos: 5 })
    })
    montar()
    await screen.findByRole('button', { name: 'Modificar' })
    aviso() // pide la 4 (lenta)
    await waitFor(() => expect(soltar).toBeDefined())
    aviso() // pide la 5 (rápida)
    expect(await screen.findByText('5')).toBeInTheDocument()
    soltar()
    await new Promise((r) => setTimeout(r, 30))
    expect(screen.getByText('5')).toBeInTheDocument()
    expect(screen.queryByText('4')).toBeNull()
  })
})
