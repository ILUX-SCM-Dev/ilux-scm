import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api.js'

// La cámara no existe en jsdom: el escáner de prueba "lee" un código con un botón
vi.mock('../componentes/Scanner.jsx', () => ({
  default: ({ onCodigo }) => (
    <button type="button" onClick={() => onCodigo('300')}>
      leer 300
    </button>
  ),
}))

const catalogo = [
  { id: 1, codigo: '100', nombre: 'Cable', unidad: 'MT', admite_decimales: true, tipo: 'MATERIAL' },
  { id: 2, codigo: '200', nombre: 'Tubo', unidad: 'UND', admite_decimales: false, tipo: 'MATERIAL' },
  { id: 3, codigo: '300', nombre: 'Cinta', unidad: 'UND', admite_decimales: false, tipo: 'MATERIAL' },
]
const app = { maestros: { catalogo }, avisar: vi.fn(), online: true, puede: () => true }
vi.mock('../contexto.jsx', () => ({ useApp: () => app }))
const { api, descargar } = vi.hoisted(() => ({
  api: { get: vi.fn(), patch: vi.fn(), post: vi.fn() },
  descargar: vi.fn(),
}))
vi.mock('../api.js', async (orig) => ({ ...(await orig()), api, descargar }))
const { default: PrepararDespacho } = await import('./PrepararDespacho.jsx')

const prep = (extra = {}) => ({
  id: 'r1',
  numero: null,
  estado: 'EN_PREPARACION',
  estado_nombre: 'En preparación',
  creada_por_nombre: 'Andrés',
  creada_en: '2030-01-03T10:00:00Z',
  version: 2,
  acciones: ['editar', 'descartar', 'generar'],
  solicitud_datos: {
    id: 's1',
    numero: 'SOL-2030-0007',
    proyecto_nombre: 'Obra norte',
    cliente_nombre: 'Cliente Demo',
    solicitante_nombre: 'Oscar',
    fecha_requerida: '2030-01-10',
    observaciones: '',
  },
  pedido: [
    { material: 1, codigo: '100', nombre: 'Cable', unidad: 'MT', pedido: '12.50', pendiente: '12.50' },
    { material: 2, codigo: '200', nombre: 'Tubo', unidad: 'UND', pedido: '4.00', pendiente: '4.00' },
  ],
  elementos: [
    {
      material: 1,
      codigo: '100',
      nombre: 'Cable',
      unidad: 'MT',
      admite_decimales: true,
      cantidad: '12.50',
      observacion: '',
    },
    {
      material: 2,
      codigo: '200',
      nombre: 'Tubo',
      unidad: 'UND',
      admite_decimales: false,
      cantidad: '4.00',
      observacion: '',
    },
  ],
  ...extra,
})
const montar = () =>
  render(
    <MemoryRouter initialEntries={['/despachos/r1']}>
      <Routes>
        <Route path="/despachos/:id" element={<PrepararDespacho />} />
        <Route path="/solicitudes/:id" element={<p>SOLICITUD</p>} />
      </Routes>
    </MemoryRouter>,
  )
const aviso = (id = 'r1') =>
  window.dispatchEvent(new CustomEvent('ilux:aviso', { detail: { tipo: 'remision.cambio', id } }))

describe('Preparar el despacho (#40)', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    app.online = true
  })

  it('muestra lo pedido al lado de la copia de trabajo', async () => {
    api.get.mockResolvedValue(prep())
    montar()
    expect(await screen.findByRole('heading', { name: 'Preparar despacho · SOL-2030-0007' })).toBeInTheDocument()
    const pedido = screen.getByRole('region', { name: 'Lo pedido en la solicitud' })
    expect(within(pedido).getAllByRole('row')).toHaveLength(3)
    const envio = screen.getByRole('region', { name: 'Elementos del despacho' })
    expect(within(envio).getByText('Cable')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Guardado' })).toBeDisabled() // sin cambios no hay nada que guardar
  })

  it('AUD-141: el estado y «Última de la solicitud» van en su renglón, aparte de quién la abrió', async () => {
    api.get.mockResolvedValue(prep({ es_ultima: true }))
    montar()
    const ultima = await screen.findByText('Última de la solicitud')
    expect(ultima.parentElement).toHaveClass('fila-izq')
    expect(ultima.parentElement).toHaveTextContent(/^En preparaciónÚltima de la solicitud$/)
    expect(screen.getByText(/Abierta por Andrés/)).toBeInTheDocument()
  })

  it('quita uno, agrega otro con el escáner y guarda con la versión que se cargó', async () => {
    api.get.mockResolvedValue(prep())
    api.patch.mockResolvedValue(prep({ version: 3 }))
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Eliminar Tubo' }))
    await userEvent.click(screen.getByRole('button', { name: 'Escanear código' }))
    await userEvent.click(screen.getByRole('button', { name: 'leer 300' }))
    await userEvent.type(screen.getByLabelText('Cantidad'), '3')
    await userEvent.click(screen.getByRole('button', { name: /Agregar/ }))
    await userEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    await waitFor(() => expect(api.patch).toHaveBeenCalled())
    expect(api.patch).toHaveBeenCalledWith('/despachos/r1/', {
      version: 2,
      elementos: [
        { material: 1, cantidad: '12.5', observacion: '' },
        { material: 3, cantidad: '3', observacion: '' },
      ],
    })
  })

  describe('AUD-127: un elemento a medias no se genera ni se guarda sin avisar', () => {
    const cambiarTubo = async (en = screen) => {
      await userEvent.click(en.getByRole('button', { name: 'Editar Tubo' }))
      await userEvent.clear(en.getByLabelText('Cantidad'))
      await userEvent.type(en.getByLabelText('Cantidad'), '2')
    }

    it('generar y guardar no siguen con una fila a medio cambiar', async () => {
      api.get.mockResolvedValue(prep())
      montar()
      await screen.findByRole('button', { name: 'Editar Tubo' })
      await cambiarTubo()
      await userEvent.click(screen.getByRole('button', { name: 'Generar remisión' }))
      expect(screen.getByRole('alert')).toHaveTextContent('Estás cambiando «Tubo» y falta guardarlo.')
      expect(screen.queryByRole('dialog')).toBeNull()
      expect(screen.getByLabelText('Cantidad')).toHaveFocus()
      await userEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))
      expect(api.patch).not.toHaveBeenCalled()
      api.patch.mockResolvedValue(prep({ version: 3 }))
      await userEvent.click(screen.getByRole('button', { name: 'Cambiar en la lista' }))
      await userEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))
      expect(api.patch.mock.calls[0][1].elementos[1]).toEqual({ material: 2, cantidad: '2', observacion: '' })
    })

    it('si otra persona la cambia mientras tanto, avisa y no le mueve la fila', async () => {
      api.get.mockResolvedValue(prep())
      montar()
      await screen.findByRole('button', { name: 'Editar Tubo' })
      await cambiarTubo()
      api.get.mockResolvedValue(prep({ version: 3, elementos: [] }))
      aviso()
      expect(await screen.findByText(/Otra persona de almacén cambió/)).toBeInTheDocument()
      expect(screen.getByLabelText('Cantidad')).toHaveValue('2')
    })

    it('modificar la remisión: el botón apagado dice por qué y lo que está a medias no se pierde', async () => {
      const acciones = ['modificar']
      const extra = { estado: 'DESPACHADA', numero: 5121, numero_texto: '5121', version_vigente: 1, versiones: [] }
      api.get.mockResolvedValue(prep({ ...extra, acciones }))
      montar()
      await userEvent.click(await screen.findByRole('button', { name: 'Modificar (versión nueva)' }))
      const editor = within(screen.getByRole('region', { name: /Modificar la remisión 5121/ }))
      const boton = editor.getByRole('button', { name: 'Guardar versión nueva' })
      expect(boton).toBeDisabled()
      expect(editor.getByText(/cambia, agrega o quita un elemento de la lista/)).toBeInTheDocument()
      await cambiarTubo(editor)
      expect(boton).toBeEnabled()
      expect(editor.getByText('Estás cambiando «Tubo» y falta guardarlo.')).toBeInTheDocument()
      await userEvent.type(editor.getByLabelText(/Motivo/), 'Salieron 2')
      await userEvent.click(boton)
      expect(editor.getByRole('alert')).toHaveTextContent('Toca «Cambiar en la lista»')
      expect(api.post).not.toHaveBeenCalled()
      await userEvent.click(editor.getAllByRole('button', { name: 'Cancelar' })[0]) // el de la fila
      for (const n of ['Cable', 'Tubo']) await userEvent.click(editor.getByRole('button', { name: `Eliminar ${n}` }))
      expect(boton).toBeDisabled()
      expect(editor.getByText(/La lista quedó vacía/)).toBeInTheDocument()
    })
  })

  it('si otra persona guardó antes (409) avisa y no pisa su trabajo', async () => {
    api.get.mockResolvedValue(prep())
    api.patch.mockRejectedValue(new ApiError('Versión vieja', 409, 'version'))
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Eliminar Tubo' }))
    await userEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    expect(await screen.findByText(/Otra persona de almacén cambió esta preparación/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Guardar cambios' })).toBeDisabled()
    expect(api.patch).toHaveBeenCalledTimes(1)
    api.get.mockResolvedValue(prep({ version: 5 }))
    await userEvent.click(screen.getByRole('button', { name: /Ver la versión actual/ }))
    expect(await screen.findByRole('button', { name: 'Eliminar Tubo' })).toBeInTheDocument()
    expect(screen.queryByText(/Otra persona de almacén/)).toBeNull()
  })

  it('un cambio en vivo recarga si no hay cambios propios; si los hay, avisa', async () => {
    api.get.mockResolvedValue(prep())
    montar()
    await screen.findByRole('button', { name: 'Eliminar Tubo' })
    api.get.mockResolvedValue(prep({ version: 3, elementos: prep().elementos.slice(0, 1) }))
    aviso()
    await waitFor(() => expect(screen.queryByRole('button', { name: 'Eliminar Tubo' })).toBeNull())
    await userEvent.click(screen.getByRole('button', { name: 'Eliminar Cable' }))
    api.get.mockResolvedValue(prep({ version: 4 }))
    aviso()
    expect(await screen.findByText(/Otra persona de almacén cambió/)).toBeInTheDocument()
    aviso('otra') // de otra preparación: no importa
  })

  it('AUD-84: el aviso de lo que hizo la misma persona no se confunde con un cambio de otra', async () => {
    api.get.mockResolvedValue(prep())
    api.patch.mockResolvedValue(prep({ version: 3, elementos: prep().elementos.slice(0, 1) }))
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Eliminar Tubo' }))
    const antes = api.get.mock.calls.length
    aviso() // llega con cambios sin guardar, pero la versión es la que ya se ve
    await waitFor(() => expect(api.get.mock.calls.length).toBeGreaterThan(antes))
    await new Promise((r) => setTimeout(r, 30))
    expect(screen.queryByText(/Otra persona de almacén/)).toBeNull()
    expect(screen.queryByRole('button', { name: 'Eliminar Tubo' })).toBeNull() // su cambio sigue ahí
    await userEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    expect(await screen.findByRole('button', { name: 'Generar remisión' })).toBeEnabled()
  })

  it('AUD-84: si la descartan mientras se edita, avisa; si solo falló la red, no', async () => {
    api.get.mockResolvedValue(prep())
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Eliminar Tubo' }))
    api.get.mockRejectedValue(new ApiError('Sin conexión', 0))
    const antes = api.get.mock.calls.length
    aviso()
    await waitFor(() => expect(api.get.mock.calls.length).toBeGreaterThan(antes))
    await new Promise((r) => setTimeout(r, 30))
    expect(screen.queryByText(/Otra persona de almacén|Sin conexión/)).toBeNull()
    api.get.mockRejectedValue(new ApiError('No lo encontramos', 404))
    aviso()
    expect(await screen.findByText(/Otra persona de almacén cambió/)).toBeInTheDocument()
  })

  it('descartar pide confirmación y vuelve a la solicitud', async () => {
    api.get.mockResolvedValue(prep())
    api.post.mockResolvedValue({ solicitud: 's1', solicitud_estado: 'AUTORIZADA' })
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Descartar preparación' }))
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Descartar' }))
    expect(api.post).toHaveBeenCalledWith('/despachos/r1/descartar/', { version: 2 })
    expect(await screen.findByText('SOLICITUD')).toBeInTheDocument()
  })

  it('generada: muestra el número, lo enviado y lo que queda pendiente, sin botones', async () => {
    api.get.mockResolvedValue(
      prep({
        estado: 'GENERADA',
        estado_nombre: 'Generada',
        numero: 5121,
        numero_texto: '5121',
        generada_en: '2030-01-04T10:00:00Z',
        generada_por_nombre: 'Andrés',
        acciones: [],
        elementos: prep().elementos.map((e, i) => ({ ...e, pendiente: i ? '1.00' : '0.00' })),
      }),
    )
    montar()
    expect(await screen.findByRole('heading', { name: 'Remisión N.º 5121' })).toBeInTheDocument()
    const tabla = screen.getByRole('region', { name: 'Elementos de la remisión' })
    expect(within(tabla).getAllByRole('row')[2]).toHaveTextContent('Tubo')
    expect(within(tabla).getAllByRole('row')[2]).toHaveTextContent('1')
    expect(screen.queryByRole('button', { name: /Guardar|Generar|Descartar/ })).toBeNull()
  })

  it('#165: con permiso de bitácora muestra el historial de la remisión', async () => {
    const generada = prep({ estado: 'GENERADA', numero: 5121, numero_texto: '5121', acciones: [] })
    api.get.mockImplementation(async (r) =>
      r === '/despachos/r1/historial/'
        ? [
            {
              fecha: '2030-01-04T10:00:00Z',
              usuario_nombre: 'Andrés',
              accion: 'DESPACHAR',
              accion_nombre: 'Despachó',
              cambios: { estado: ['Generada', 'Despachada'] },
              detalle: '',
            },
          ]
        : generada,
    )
    montar()
    expect(await screen.findByRole('heading', { name: 'Cambios registrados' })).toBeInTheDocument()
    expect(screen.getByText('Generada → Despachada')).toBeInTheDocument()
  })

  it('#165: sin permiso de bitácora (almacén) no pide el historial', async () => {
    app.puede = (a) => a !== 'bitacora.ver'
    try {
      api.get.mockResolvedValue(prep({ estado: 'GENERADA', numero: 5121, numero_texto: '5121', acciones: [] }))
      montar()
      expect(await screen.findByRole('heading', { name: 'Remisión N.º 5121' })).toBeInTheDocument()
      expect(api.get).not.toHaveBeenCalledWith('/despachos/r1/historial/')
      expect(screen.queryByRole('heading', { name: 'Cambios registrados' })).toBeNull()
    } finally {
      app.puede = () => true
    }
  })

  it('generar: hay que guardar antes; sugiere «última» cuando se envía todo y manda la versión', async () => {
    api.get.mockResolvedValue(prep())
    api.patch.mockResolvedValue(prep({ version: 3, elementos: prep().elementos.slice(0, 1) }))
    api.post.mockResolvedValue(
      prep({
        estado: 'GENERADA',
        estado_nombre: 'Generada',
        numero: 5121,
        numero_texto: '5121',
        acciones: [],
        version: 4,
      }),
    )
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Eliminar Tubo' }))
    expect(screen.getByRole('button', { name: 'Generar remisión' })).toBeDisabled()
    expect(screen.getByText('Guarda los cambios antes de generar la remisión.')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    await waitFor(() => expect(screen.getByRole('button', { name: 'Generar remisión' })).toBeEnabled())
    await userEvent.click(screen.getByRole('button', { name: 'Generar remisión' }))
    const d = screen.getByRole('dialog')
    // Falta el tubo: no la propone como última
    expect(within(d).getByRole('checkbox')).not.toBeChecked()
    expect(within(d).getByText(/Todavía queda algo pendiente/)).toBeInTheDocument()
    await userEvent.click(within(d).getByRole('button', { name: 'Generar' }))
    expect(api.post).toHaveBeenCalledWith('/despachos/r1/generar/', { version: 3, es_ultima: false })
    expect(await screen.findByRole('heading', { name: 'Remisión N.º 5121' })).toBeInTheDocument()
  })

  it('generar con todo lo que falta la propone como la última', async () => {
    api.get.mockResolvedValue(prep())
    api.post.mockResolvedValue(prep({ estado: 'GENERADA', numero_texto: '5122', acciones: [] }))
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Generar remisión' }))
    const d = screen.getByRole('dialog')
    expect(within(d).getByRole('checkbox')).toBeChecked()
    await userEvent.click(within(d).getByRole('button', { name: 'Generar' }))
    expect(api.post).toHaveBeenCalledWith('/despachos/r1/generar/', { version: 2, es_ultima: true })
  })

  it('despachar (#43): conductor obligatorio, sugiere los ya usados y queda en la remisión', async () => {
    const generada = prep({
      estado: 'GENERADA',
      estado_nombre: 'Generada',
      numero: 5121,
      numero_texto: '5121',
      acciones: ['despachar'],
      version: 4,
    })
    api.get.mockImplementation(async (r) => (r.startsWith('/despachos/conductores/') ? ['Juan Pérez'] : generada))
    api.post.mockResolvedValue({
      ...generada,
      estado: 'DESPACHADA',
      estado_nombre: 'Despachada',
      acciones: [],
      conductor: 'Juan Pérez',
      despachada_en: '2030-01-05T08:00:00Z',
      despachada_por_nombre: 'Andrés',
    })
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Despachar' }))
    expect(await screen.findByText('Escribe el nombre de quien lleva la remisión.')).toBeInTheDocument()
    expect(api.post).not.toHaveBeenCalled()
    await userEvent.type(screen.getByLabelText(/Conductor/), 'Ju')
    await userEvent.click(await screen.findByRole('option', { name: 'Juan Pérez' }))
    await userEvent.click(screen.getByRole('button', { name: 'Despachar' }))
    expect(api.post).toHaveBeenCalledWith('/despachos/r1/despachar/', { version: 4, conductor: 'Juan Pérez' })
    expect(await screen.findByText(/con Juan Pérez el/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Despachar' })).toBeNull()
  })

  it('AUD-35: con el diálogo de generar abierto otra persona cambia la preparación: no deja generar', async () => {
    api.get.mockResolvedValue(prep())
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Generar remisión' }))
    const dialogo = screen.getByRole('dialog')
    // Otra persona quita el tubo y guarda: llega en vivo y la pantalla se recarga sola (no había cambios propios)
    api.get.mockResolvedValue(prep({ version: 3, elementos: prep().elementos.slice(0, 1) }))
    aviso()
    expect(await within(dialogo).findByText(/La preparación cambió mientras tenías esto abierto \(versión 2 → 3\)/))
    expect(within(dialogo).getByRole('button', { name: 'Generar' })).toBeDisabled()
    expect(within(dialogo).getByRole('checkbox')).toBeDisabled()
    await userEvent.click(within(dialogo).getByRole('button', { name: 'Cerrar y ver la versión actual' }))
    expect(api.post).not.toHaveBeenCalled()
    expect(screen.queryByRole('dialog')).toBeNull()
  })

  it('AUD-35: genera con la versión que se revisó al abrir, no con una posterior', async () => {
    api.get.mockResolvedValue(prep())
    let responder
    api.post.mockImplementation(() => new Promise((ok) => (responder = ok)))
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Generar remisión' }))
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Generar' }))
    expect(api.post).toHaveBeenCalledWith('/despachos/r1/generar/', { version: 2, es_ultima: true })
    // Mientras se genera llega el aviso propio con una consulta vieja (aún en preparación) que responde tarde
    let consultaVieja
    api.get.mockImplementation(() => new Promise((ok) => (consultaVieja = ok)))
    aviso()
    responder(prep({ version: 3, estado: 'GENERADA', estado_nombre: 'Generada', numero_texto: '5121', acciones: [] }))
    expect(await screen.findByRole('heading', { name: 'Remisión N.º 5121' })).toBeInTheDocument()
    consultaVieja(prep({ version: 2 })) // AUD-39: respuesta fuera de orden, se ignora
    await new Promise((r) => setTimeout(r, 0))
    expect(screen.getByRole('heading', { name: 'Remisión N.º 5121' })).toBeInTheDocument()
  })

  it('AUD-35: con el diálogo de descartar abierto cambia la preparación: no deja descartar', async () => {
    api.get.mockResolvedValue(prep())
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Descartar preparación' }))
    api.get.mockResolvedValue(prep({ version: 3 }))
    aviso()
    const dialogo = screen.getByRole('dialog')
    expect(await within(dialogo).findByText(/cambió mientras tenías esto abierto/)).toBeInTheDocument()
    expect(within(dialogo).getByRole('button', { name: 'Descartar' })).toBeDisabled()
    expect(api.post).not.toHaveBeenCalled()
  })

  it('AUD-37: marcarla última con algo pendiente muestra lo que queda sin enviar', async () => {
    api.get.mockResolvedValue(prep({ elementos: prep().elementos.slice(0, 1) })) // sin el tubo
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Generar remisión' }))
    const dialogo = screen.getByRole('dialog')
    const casilla = within(dialogo).getByRole('checkbox')
    expect(casilla).not.toBeChecked() // falta algo: no viene marcada
    await userEvent.click(casilla)
    expect(within(dialogo).getByText('Queda sin enviar:')).toBeInTheDocument()
    expect(within(dialogo).getByRole('listitem')).toHaveTextContent('Tubo: 4 UND')
    expect(dialogo).not.toHaveTextContent('200') // AUD-112: por su nombre
  })

  it('AUD-39: lo que se edita mientras llega una recarga no se pierde; si es más nueva, avisa', async () => {
    api.get.mockResolvedValue(prep())
    montar()
    await screen.findByRole('button', { name: 'Eliminar Tubo' })
    let responder
    api.get.mockImplementation(() => new Promise((ok) => (responder = ok)))
    aviso() // sin cambios propios: pide la versión actual…
    await userEvent.click(screen.getByRole('button', { name: 'Eliminar Tubo' })) // …y la persona edita mientras tanto
    responder(prep({ version: 3 }))
    expect(await screen.findByText(/Otra persona de almacén cambió esta preparación/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Eliminar Tubo' })).toBeNull() // su cambio sigue ahí
  })

  it('AUD-39: lo que se edita mientras se guarda no lo reemplaza la respuesta', async () => {
    api.get.mockResolvedValue(prep())
    let responder
    api.patch.mockImplementation(() => new Promise((ok) => (responder = ok)))
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Eliminar Tubo' }))
    await userEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    await userEvent.click(screen.getByRole('button', { name: 'Eliminar Cable' })) // sigue editando
    responder(prep({ version: 3, elementos: prep().elementos.slice(0, 1) }))
    await waitFor(() => expect(screen.getByRole('button', { name: 'Guardar cambios' })).toBeEnabled())
    expect(screen.queryByRole('button', { name: 'Eliminar Cable' })).toBeNull()
    api.patch.mockResolvedValue(prep({ version: 4, elementos: [] }))
    await userEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    expect(api.patch.mock.calls[1][1]).toEqual({ version: 3, elementos: [] }) // sobre lo recién guardado
  })

  describe('#44: modificar, anular y no llegó', () => {
    const generada = (extra = {}) =>
      prep({
        estado: 'DESPACHADA',
        estado_nombre: 'Despachada',
        numero: 5121,
        numero_texto: '5121',
        version: 6,
        version_vigente: 1,
        conductor: 'Ana',
        acciones: ['modificar', 'no_entregada', 'anular'],
        versiones: [
          { numero: 1, vigente: true, motivo: '', creada_por_nombre: 'Andrés', creada_en: '2030-01-03T10:00:00Z' },
        ],
        ...extra,
      })

    it('modificar: versión nueva con motivo obligatorio y la versión que se vio', async () => {
      api.get.mockResolvedValue(generada())
      api.post.mockResolvedValue(generada({ version: 7, version_vigente: 2, acciones: [] }))
      montar()
      await userEvent.click(await screen.findByRole('button', { name: 'Modificar (versión nueva)' }))
      const editor = screen.getByRole('region', { name: /Modificar la remisión 5121/ })
      expect(within(editor).getByRole('button', { name: 'Guardar versión nueva' })).toBeDisabled() // sin cambios
      await userEvent.click(within(editor).getByRole('button', { name: 'Eliminar Tubo' }))
      await userEvent.click(within(editor).getByRole('button', { name: 'Guardar versión nueva' }))
      expect(await within(editor).findByText(/Escribe el motivo/)).toBeInTheDocument()
      expect(api.post).not.toHaveBeenCalled()
      await userEvent.type(within(editor).getByLabelText(/Motivo/), 'El tubo no salió')
      await userEvent.click(within(editor).getByRole('button', { name: 'Guardar versión nueva' }))
      expect(api.post).toHaveBeenCalledWith('/despachos/r1/modificar/', {
        version: 6,
        motivo: 'El tubo no salió',
        elementos: [{ material: 1, cantidad: '12.5', observacion: '' }],
      })
    })

    it('anular avisa si es la última de una solicitud cerrada y pide motivo', async () => {
      api.get.mockResolvedValue(
        generada({ es_ultima: true, solicitud_datos: { ...prep().solicitud_datos, estado: 'REMISIONADA' } }),
      )
      api.post.mockResolvedValue(
        generada({
          estado: 'ANULADA',
          estado_nombre: 'Anulada',
          acciones: [],
          motivo_anulacion: 'Error',
          anulada_por_nombre: 'Andrés',
          anulada_en: '2030-01-05T10:00:00Z',
        }),
      )
      montar()
      await userEvent.click(await screen.findByRole('button', { name: 'Anular' }))
      const dialogo = screen.getByRole('dialog')
      expect(within(dialogo).getByText(/la solicitud sigue «Remisionada»/)).toBeInTheDocument()
      await userEvent.click(within(dialogo).getByRole('button', { name: 'Anular' }))
      expect(api.post).not.toHaveBeenCalled()
      await userEvent.type(within(dialogo).getByLabelText(/Motivo/), 'Error')
      await userEvent.click(within(dialogo).getByRole('button', { name: 'Anular' }))
      expect(api.post).toHaveBeenCalledWith('/despachos/r1/anular/', { version: 6, motivo: 'Error' })
      expect(await screen.findByText(/Anulada por Andrés/)).toBeInTheDocument()
    })

    it('no llegó: si la remisión cambia con el diálogo abierto, no deja confirmar', async () => {
      api.get.mockResolvedValue(generada())
      montar()
      await userEvent.click(await screen.findByRole('button', { name: 'No llegó a la obra' }))
      api.get.mockResolvedValue(generada({ version: 7 }))
      window.dispatchEvent(new CustomEvent('ilux:aviso', { detail: { tipo: 'remision.cambio', id: 'r1' } }))
      const dialogo = screen.getByRole('dialog')
      expect(
        await within(dialogo).findByText(/cambió mientras tenías esto abierto \(versión 6 → 7\)/),
      ).toBeInTheDocument()
      expect(within(dialogo).getByRole('button', { name: 'Marcar como pendiente de entrega' })).toBeDisabled()
    })

    it('muestra las versiones anteriores con su motivo', async () => {
      api.get.mockResolvedValue(
        generada({
          version_vigente: 2,
          versiones: [
            {
              numero: 2,
              vigente: true,
              motivo: 'Faltó cable',
              creada_por_nombre: 'Andrés',
              creada_en: '2030-01-04T10:00:00Z',
            },
            {
              numero: 1,
              vigente: false,
              motivo: '',
              creada_por_nombre: 'Andrés',
              creada_en: '2030-01-03T10:00:00Z',
              elementos: [{ material: 1, codigo: '100', nombre: 'Cable', unidad: 'MT', cantidad: '20.00' }],
            },
          ],
        }),
      )
      montar()
      expect(await screen.findByText(/Vigente: versión 2 · motivo: Faltó cable/)).toBeInTheDocument()
      expect(screen.getByText(/Versión 1 · original/)).toBeInTheDocument()
    })

    it('después de modificar, despachar parte de la versión nueva (no la ve como cambio ajeno)', async () => {
      api.get.mockResolvedValue(
        generada({
          estado: 'GENERADA',
          estado_nombre: 'Generada',
          conductor: '',
          acciones: ['despachar', 'modificar', 'anular'],
        }),
      )
      api.post.mockResolvedValueOnce(
        generada({
          estado: 'GENERADA',
          estado_nombre: 'Generada',
          conductor: '',
          version: 7,
          version_vigente: 2,
          acciones: ['despachar', 'modificar', 'anular'],
        }),
      )
      montar()
      await userEvent.click(await screen.findByRole('button', { name: 'Modificar (versión nueva)' }))
      const editor = screen.getByRole('region', { name: /Modificar la remisión 5121/ })
      await userEvent.click(within(editor).getByRole('button', { name: 'Eliminar Tubo' }))
      await userEvent.type(within(editor).getByLabelText(/Motivo/), 'x')
      await userEvent.click(within(editor).getByRole('button', { name: 'Guardar versión nueva' }))
      await userEvent.type(await screen.findByLabelText(/Conductor/), 'Ana')
      expect(screen.queryByText(/La remisión cambió mientras la tenías abierta/)).toBeNull()
      api.post.mockResolvedValueOnce(generada({ version: 8, acciones: [] }))
      await userEvent.click(screen.getByRole('button', { name: 'Despachar' }))
      expect(api.post).toHaveBeenLastCalledWith('/despachos/r1/despachar/', { version: 7, conductor: 'Ana' })
    })

    it('#45: PDF de consulta, Excel y el PDF oficial de cada versión', async () => {
      descargar.mockResolvedValue()
      api.get.mockResolvedValue(
        generada({
          version_vigente: 2,
          versiones: [
            {
              numero: 2,
              vigente: true,
              motivo: 'Faltó cable',
              creada_por_nombre: 'Andrés',
              creada_en: '2030-01-04T10:00:00Z',
              pdf_oficial: true,
            },
            {
              numero: 1,
              vigente: false,
              motivo: '',
              creada_por_nombre: 'Andrés',
              creada_en: '2030-01-03T10:00:00Z',
              pdf_oficial: true,
              elementos: [],
            },
          ],
        }),
      )
      montar()
      await userEvent.click(await screen.findByRole('button', { name: 'PDF de la remisión 5121' }))
      expect(descargar).toHaveBeenCalledWith('/despachos/r1/pdf/')
      await userEvent.click(screen.getByRole('button', { name: 'Excel de la remisión 5121' }))
      expect(descargar).toHaveBeenCalledWith('/despachos/r1/excel/')
      await userEvent.click(screen.getByText(/Versión 1 · original/))
      await userEvent.click(screen.getByRole('button', { name: 'PDF oficial de la versión 1' }))
      expect(descargar).toHaveBeenCalledWith('/despachos/r1/pdf/?version=1')
    })

    it('#48: muestra quién recibió y las novedades', async () => {
      api.get.mockResolvedValue(
        generada({
          estado: 'RECIBIDA_NOVEDADES',
          estado_nombre: 'Recibida con novedades',
          acciones: ['modificar'],
          recepcion: {
            id: 'rc1',
            receptor_nombre: 'Ana Ruiz',
            recibida_en: '2030-01-06T15:00:00Z',
            con_novedades: true,
            version: 1,
            version_desactualizada: false,
            firmo_esta_version: true,
            aviso: '',
            elementos: [
              { elemento: 1, material: 1, resultado: 'RECIBIDO', recibido: '12.50', novedad: '' },
              { elemento: 2, material: 2, resultado: 'NOVEDAD', recibido: '3.00', novedad: 'Uno roto' },
            ],
          },
        }),
      )
      montar()
      expect(await screen.findByText(/Recibida por/)).toHaveTextContent('Ana Ruiz')
      expect(screen.getByText('Tubo', { selector: 'strong' }).closest('li')).toHaveTextContent(
        'Tubo: llegó 3 de 4 UND. Uno roto',
      ) // AUD-112
      // #51: el soporte de recepción guardado
      descargar.mockResolvedValue()
      await userEvent.click(screen.getByRole('button', { name: 'Soporte de recepción' }))
      expect(descargar).toHaveBeenCalledWith('/recepciones/rc1/pdf/', 'Soporte_recepcion.pdf')
      await userEvent.click(screen.getByRole('button', { name: 'Excel del soporte' }))
      expect(descargar).toHaveBeenCalledWith('/recepciones/rc1/excel/', 'Soporte_recepcion.xlsx')
    })

    it('#51: sin señal el soporte no se descarga y la pantalla lo dice', async () => {
      app.online = false
      api.get.mockResolvedValue(
        generada({
          estado: 'RECIBIDA',
          estado_nombre: 'Recibida',
          recepcion: {
            id: 'rc1',
            receptor_nombre: 'Ana Ruiz',
            recibida_en: '2030-01-06T15:00:00Z',
            con_novedades: false,
            version: 1,
            firmo_esta_version: true,
            aviso: '',
            elementos: [],
          },
        }),
      )
      montar()
      expect(await screen.findByRole('button', { name: 'Soporte de recepción' })).toBeDisabled()
      expect(screen.getByRole('button', { name: 'Excel del soporte' })).toBeDisabled()
      expect(screen.getByText('Necesitas conexión para descargarlo.')).toBeInTheDocument()
    })

    it('#157 (RN8): si la firma es de otra versión lo avisa y compara con la versión firmada', async () => {
      api.get.mockResolvedValue(
        generada({
          estado: 'RECIBIDA_NOVEDADES',
          estado_nombre: 'Recibida con novedades',
          version_vigente: 2,
          versiones: [
            {
              numero: 2,
              motivo: 'Corrección',
              creada_por_nombre: 'Andrés',
              creada_en: '2030-01-07T10:00:00Z',
              elementos: [],
            },
            {
              numero: 1,
              motivo: '',
              creada_por_nombre: 'Andrés',
              creada_en: '2030-01-03T10:00:00Z',
              elementos: [{ material: 2, codigo: '200', nombre: 'Tubo', cantidad: '6.00', unidad: 'UND' }],
            },
          ],
          recepcion: {
            receptor_nombre: 'Ana Ruiz',
            recibida_en: '2030-01-06T15:00:00Z',
            con_novedades: true,
            version: 1,
            version_desactualizada: false,
            firmo_esta_version: false,
            aviso:
              'Esta versión (2) no tiene firma de recepción. La recepción que firmó Ana Ruiz el 06/01/2030 10:00 corresponde a la versión 1. Su soporte de recepción tiene la firma.',
            elementos: [{ elemento: 9, material: 2, resultado: 'NOVEDAD', recibido: '3.00', novedad: 'Uno roto' }],
          },
        }),
      )
      montar()
      expect(await screen.findByText(/no tiene firma de recepción/)).toHaveTextContent(
        'corresponde a la versión 1. Su soporte de recepción tiene la firma.',
      )
      expect(screen.queryByText(/Recibida por/)).not.toBeInTheDocument()
      expect(screen.getByText('Novedades de la versión 1:')).toBeInTheDocument()
      expect(screen.getByText('Tubo', { selector: 'strong' }).closest('li')).toHaveTextContent(
        'Tubo: llegó 3 de 6 UND. Uno roto',
      ) // la cantidad de la versión 1
    })
  })
})
