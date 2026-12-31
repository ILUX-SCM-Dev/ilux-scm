import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api.js'
import { borrarTodo, leerDato } from './almacen.js'

// AUD-129 B: lo cambiado al preparar un despacho, al modificar una solicitud en revisión o al modificar una remisión
// sigue ahí al volver, con «Seguir con mis cambios» y «Empezar de nuevo»
const catalogo = [
  { id: 1, codigo: '100', nombre: 'Cable', unidad: 'MT', admite_decimales: true, tipo: 'MATERIAL' },
  { id: 2, codigo: '200', nombre: 'Tubo', unidad: 'UND', admite_decimales: false, tipo: 'MATERIAL' },
]
const app = { user: { id: 7 }, maestros: { catalogo }, avisar: vi.fn(), online: true, puede: () => false }
vi.mock('../contexto.jsx', () => ({ useApp: () => app }))
const { api } = vi.hoisted(() => ({ api: { get: vi.fn(), patch: vi.fn(), post: vi.fn() } }))
vi.mock('../api.js', async (orig) => ({ ...(await orig()), api }))
const { default: PrepararDespacho } = await import('../paginas/PrepararDespacho.jsx')
const { default: DetalleSolicitud } = await import('../paginas/DetalleSolicitud.jsx')

const elementos = [
  { material: 1, codigo: '100', nombre: 'Cable', unidad: 'MT', admite_decimales: true, cantidad: '12.50' },
  { material: 2, codigo: '200', nombre: 'Tubo', unidad: 'UND', admite_decimales: false, cantidad: '4.00' },
]
const solicitud = (extra = {}) => ({
  id: 's1',
  numero: 'SOL-1',
  numero_mostrado: 'SOL-1',
  estado: 'EN_REVISION',
  estado_nombre: 'En revisión',
  solicitante: 5,
  solicitante_nombre: 'Oscar',
  proyecto: 7,
  proyecto_nombre: 'Obra norte',
  fecha_requerida: '2030-01-10',
  observaciones: '',
  creada_en: '2030-01-01T10:00:00Z',
  elementos,
  actividades: ['Tender cable'],
  devoluciones: [],
  autorizaciones: [],
  aprobacion_cliente: null,
  acciones: ['editar', 'devolver', 'aprobar_revision'],
  version: 3,
  ...extra,
})
const preparacion = (extra = {}) => ({
  id: 'r1',
  numero: null,
  estado: 'EN_PREPARACION',
  estado_nombre: 'En preparación',
  creada_por_nombre: 'Andrés',
  creada_en: '2030-01-03T10:00:00Z',
  version: 2,
  acciones: ['editar', 'descartar', 'generar'],
  solicitud_datos: solicitud(),
  pedido: [],
  elementos,
  ...extra,
})
const remision = (extra = {}) =>
  preparacion({
    estado: 'DESPACHADA',
    estado_nombre: 'Despachada',
    numero: 51,
    numero_texto: '0051',
    version: 6,
    version_vigente: 1,
    acciones: ['modificar', 'anular'],
    versiones: [],
    ...extra,
  })

const boton = (name) => screen.findByRole('button', { name })
const tocar = async (name) => userEvent.click(await boton(name))
const TEXTO = 'Falta el andén'

// Cada pantalla: qué documento abre, cómo se cambia, cómo se ve el cambio, con qué se guarda y qué queda en el celular
const PANTALLAS = {
  'preparar el despacho': {
    ruta: '/despachos/r1',
    doc: preparacion,
    clave: 'preparar_r1',
    cambiar: () => tocar('Eliminar Tubo'),
    cambiado: () => expect(screen.queryByRole('button', { name: 'Eliminar Tubo' })).toBeNull(),
    original: () => boton('Eliminar Tubo'),
    guardar: 'Guardar cambios',
    cerrada: () => preparacion({ estado: 'GENERADA', acciones: [], version: 3 }),
    otra: /Otra persona de almacén cambió esta preparación/,
    metodo: 'patch',
    guardada: () => preparacion({ version: 3, elementos: elementos.slice(0, 1) }),
  },
  'modificar la remisión': {
    ruta: '/despachos/r1',
    doc: remision,
    clave: 'modificar_r1',
    cambiar: async () => {
      await tocar('Modificar (versión nueva)')
      await userEvent.type(screen.getByLabelText(/^Motivo/), TEXTO)
      await tocar('Eliminar Tubo')
    },
    cambiado: () => {
      expect(screen.getByLabelText(/^Motivo/)).toHaveValue(TEXTO)
      expect(screen.queryByRole('button', { name: 'Eliminar Tubo' })).toBeNull()
    },
    original: () => boton('Eliminar Tubo'),
    guardar: 'Guardar versión nueva',
    cerrada: () => remision({ estado: 'ANULADA', acciones: [], version: 7 }),
    otra: /La remisión cambió mientras tenías esto abierto/,
    metodo: 'post',
    guardada: () => remision({ version: 7, version_vigente: 2, elementos: elementos.slice(0, 1) }),
  },
  'modificar la solicitud en revisión': {
    ruta: '/solicitudes/s1',
    doc: solicitud,
    clave: 'revisar_s1',
    cambiar: async () => {
      await tocar(/^Modificar/)
      fireEvent.change(screen.getByLabelText('Observaciones'), { target: { value: TEXTO } })
    },
    cambiado: () => expect(screen.getByLabelText('Observaciones')).toHaveValue(TEXTO),
    original: () => waitFor(() => expect(screen.getByLabelText('Observaciones')).toHaveValue('')),
    guardar: 'Guardar cambios',
    cerrada: () => solicitud({ estado: 'AUTORIZADA', acciones: [], version: 4 }),
    otra: /Otra persona cambió esta solicitud mientras editabas/,
    metodo: 'patch',
    guardada: () => solicitud({ version: 4, observaciones: TEXTO }),
  },
}
const montar = (p) =>
  render(
    <MemoryRouter initialEntries={[p.ruta]}>
      <Routes>
        <Route path="/despachos/:id" element={<PrepararDespacho />} />
        <Route path="/solicitudes/:id" element={<DetalleSolicitud />} />
      </Routes>
    </MemoryRouter>,
  )
const enElCelular = (p, usuario = 7) => leerDato(`a_medias_${usuario}_${p.clave}`)
const responde = (doc) => api.get.mockImplementation(async (ruta) => (ruta.includes('?') ? { results: [] } : doc))

describe.each(Object.entries(PANTALLAS))('AUD-129: %s', (_, p) => {
  beforeEach(async () => {
    vi.clearAllMocks()
    await borrarTodo()
    app.user = { id: 7 }
    responde(p.doc())
  })
  // Cambia algo y sale: por el menú, con «atrás» o recargando la pantalla se desmonta igual
  async function cambiarYSalir() {
    const { unmount } = montar(p)
    await p.cambiar()
    await waitFor(async () => expect(await enElCelular(p)).toBeTruthy())
    expect(screen.queryByText('Seguimos donde ibas.')).toBeNull()
    unmount()
  }

  it('al volver sigue lo cambiado; «Seguir con mis cambios» solo quita el aviso, y al guardar no queda nada', async () => {
    await cambiarYSalir()
    montar(p)
    expect(await screen.findByText('Seguimos donde ibas.')).toBeInTheDocument()
    p.cambiado()
    await tocar('Seguir con mis cambios')
    expect(screen.queryByText('Seguimos donde ibas.')).toBeNull()
    p.cambiado()
    api[p.metodo].mockResolvedValue(p.guardada())
    await tocar(p.guardar)
    expect(api[p.metodo].mock.calls[0][1]).toMatchObject({ version: p.doc().version })
    await waitFor(async () => expect(await enElCelular(p)).toBeFalsy())
  })

  it('«Empezar de nuevo» deja lo que está guardado en el sistema', async () => {
    await cambiarYSalir()
    montar(p)
    await tocar('Empezar de nuevo')
    await p.original()
    expect(screen.queryByText('Seguimos donde ibas.')).toBeNull()
    await waitFor(async () => expect(await enElCelular(p)).toBeFalsy())
  })

  it('si otra persona lo cambió mientras tanto, avisa como siempre y no se guarda encima', async () => {
    await cambiarYSalir()
    responde({ ...p.doc(), version: p.doc().version + 5 })
    const { unmount } = montar(p)
    expect(await screen.findByText(p.otra)).toBeInTheDocument()
    p.cambiado()
    unmount() // salir otra vez no borra lo escrito ni hace olvidar que hay otra versión
    montar(p)
    expect(await screen.findByText(p.otra)).toBeInTheDocument()
    p.cambiado()
  })

  it('si ya no se puede cambiar, no sale y se borra', async () => {
    await cambiarYSalir()
    responde(p.cerrada())
    montar(p)
    await waitFor(async () => expect(await enElCelular(p)).toBeFalsy())
    expect(screen.queryByText('Seguimos donde ibas.')).toBeNull()
  })

  it('sin señal no se borra: sigue ahí cuando vuelve', async () => {
    await cambiarYSalir()
    api.get.mockRejectedValue(new ApiError('Sin conexión', 0))
    const { unmount } = montar(p)
    await waitFor(() => expect(api.get).toHaveBeenCalled())
    unmount()
    responde(p.doc())
    montar(p)
    expect(await screen.findByText('Seguimos donde ibas.')).toBeInTheDocument()
    p.cambiado()
  })

  it('otra persona en el mismo celular no lo ve, y al cerrar sesión no queda', async () => {
    await cambiarYSalir()
    app.user = { id: 8 }
    const { unmount } = montar(p)
    await screen.findAllByText(/Obra norte/)
    expect(screen.queryByText('Seguimos donde ibas.')).toBeNull()
    unmount()
    expect(await enElCelular(p)).toBeTruthy()
    await borrarTodo()
    expect(await enElCelular(p)).toBeFalsy()
  })
})
