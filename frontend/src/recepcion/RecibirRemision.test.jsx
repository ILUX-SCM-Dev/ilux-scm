import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api.js'
import { borrarAlSalir, borrarTodo, guardarDato, leerDato } from '../sinconexion/almacen.js'
import { setUnidades } from '../util.js'
import { idDeToken, tokenDe } from './qr.js'

// Recepción en la obra (#48–#50). Datos sintéticos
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

const rem = (extra = {}) => ({
  id: 'u-1',
  numero_texto: '5121',
  estado: 'DESPACHADA',
  estado_nombre: 'Despachada',
  version: 2,
  solicitud_numero: 'SOL-2030-0007',
  proyecto_nombre: 'Obra norte',
  cliente_nombre: '',
  conductor: 'Luis',
  elementos: [
    { id: 11, material: 1, codigo: '100', nombre: 'Cable', unidad: 'MT', admite_decimales: true, cantidad: '5.25' },
    { id: 12, material: 2, codigo: '200', nombre: 'Tubo', unidad: 'UND', admite_decimales: false, cantidad: '2.00' },
  ],
  recepcion: null,
  ...extra,
})
const app = vi.hoisted(() => ({
  maestros: { remisiones: [] },
  online: true,
  user: { id: 7 },
  avisar: vi.fn(),
  ejecutarAccion: vi.fn(),
  cola: [],
}))
vi.mock('../contexto.jsx', () => ({ useApp: () => app }))
const { api, descargar } = vi.hoisted(() => ({ api: { get: vi.fn() }, descargar: vi.fn() }))
vi.mock('../api.js', async (orig) => ({ ...(await orig()), api, descargar }))
const { default: RecibirRemision } = await import('./RecibirRemision.jsx')

const pantalla = () => (
  <MemoryRouter>
    <RecibirRemision token="u-1:firma" />
  </MemoryRouter>
)
const montar = () => render(pantalla())

beforeEach(async () => {
  await borrarTodo() // lo marcado queda en el celular (AUD-129): cada prueba empieza sin copia
  vi.clearAllMocks()
  app.online = true
  app.user = { id: 7 }
  app.maestros = { remisiones: [] }
  app.cola = []
  firma.vacia = false
  setUnidades([
    { codigo: 'MT', nombre: 'Metro' },
    { codigo: 'UND', nombre: 'Unidad' },
  ])
})

describe('Recibir una remisión (#48–#50)', () => {
  it('el QR: token del enlace y uuid para buscarla sin señal', () => {
    expect(tokenDe('https://scm.ejemplo.co/r/u-1%3Aabc')).toBe('u-1:abc')
    expect(idDeToken('u-1:abc')).toBe('u-1')
  })

  it('AUD-109: si no se puede recibir, muestra lo que dice el servidor y no deja firmar', async () => {
    const texto = 'Almacén todavía no la ha marcado como despachada. Avísale y vuelve a escanear.'
    api.get.mockResolvedValue(rem({ estado: 'GENERADA', estado_nombre: 'Generada', no_recibible: texto }))
    montar()
    expect(await screen.findByRole('alert')).toHaveTextContent(texto)
    expect(screen.queryByRole('button', { name: 'Firmar y recibir' })).toBeNull()
  })

  it('confirma cada elemento, con novedad pide descripción y cantidad, y firma', async () => {
    api.get.mockResolvedValue(rem())
    app.ejecutarAccion.mockResolvedValue({ datos: rem({ estado: 'RECIBIDA_NOVEDADES' }) })
    montar()
    expect(await screen.findByRole('heading', { name: 'Recibir remisión N.º 5121' })).toBeInTheDocument()
    expect(api.get).toHaveBeenCalledWith('/recepciones/remision/u-1%3Afirma/')
    await userEvent.click(screen.getByRole('button', { name: 'Firmar y recibir' }))
    expect(screen.getAllByText('Toca «Recibido» o «Con novedad».')).toHaveLength(2)
    expect(screen.getByText(/^Falta completar 2 elementos\./)).toBeInTheDocument()
    // El cursor ya está en lo primero que falta: si saltara después, se perdería lo que se está escribiendo
    const cable = screen.getByRole('group', { name: '¿Cómo llegó Cable?' })
    expect(within(cable).getByLabelText('Recibido')).toHaveFocus()
    await userEvent.click(screen.getByRole('button', { name: 'Todo llegó bien' }))
    const tubo = screen.getByRole('group', { name: '¿Cómo llegó Tubo?' })
    await userEvent.click(within(tubo).getByLabelText('Con novedad'))
    await userEvent.type(screen.getByLabelText(/¿Cuánto llegó\? Tubo/), '1.5')
    await userEvent.click(screen.getByRole('button', { name: 'Firmar y recibir' }))
    expect(await screen.findByText('Escribe qué pasó. Por ejemplo: «Llegó roto».')).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText(/¿Qué pasó\? Tubo/), 'Uno llegó roto')
    await userEvent.click(screen.getByRole('button', { name: 'Firmar y recibir' }))
    const mal = 'Escribe un número entero, sin decimales: se cuenta en unidades.'
    expect(await screen.findByText(mal)).toBeInTheDocument()
    // El error va junto a su campo y lo escrito sigue ahí
    expect(screen.getByLabelText(/¿Cuánto llegó\? Tubo/)).toHaveAccessibleDescription(
      `unidades de 2 que se enviaron ${mal}`,
    )
    expect(screen.getByLabelText(/¿Qué pasó\? Tubo/)).toHaveValue('Uno llegó roto')
    await userEvent.clear(screen.getByLabelText(/¿Cuánto llegó\? Tubo/))
    await userEvent.type(screen.getByLabelText(/¿Cuánto llegó\? Tubo/), '1')
    await userEvent.click(screen.getByRole('button', { name: 'Firmar y recibir' }))
    await waitFor(() => expect(app.ejecutarAccion).toHaveBeenCalled())
    const a = app.ejecutarAccion.mock.calls[0][0]
    expect([a.tipo, a.ruta, a.entidad]).toEqual(['recepcion.crear', '/recepciones/', 'remision:u-1'])
    expect(a.datos).toMatchObject({
      remision: 'u-1',
      version: 2,
      firma: 'data:image/png;base64,FIRMA',
      elementos: [
        { elemento: 11, resultado: 'RECIBIDO' },
        { elemento: 12, resultado: 'NOVEDAD', recibido: '1', novedad: 'Uno llegó roto' },
      ],
    })
    expect(await screen.findByText('Recibida y firmada.')).toBeInTheDocument()
  })

  it('AUD-112: habla por el nombre; el código no aparece en la pantalla', async () => {
    api.get.mockResolvedValue(rem())
    const { container } = montar()
    expect(await screen.findByRole('heading', { name: 'Cable' })).toBeInTheDocument()
    expect(screen.getByText('Enviado: 5,25 metros')).toBeInTheDocument()
    expect(screen.getByText('Enviado: 2 unidades')).toBeInTheDocument()
    for (const x of screen.getAllByLabelText('Con novedad')) await userEvent.click(x)
    expect(screen.getAllByText('¿Cuánto llegó?')).toHaveLength(2)
    expect(container).not.toHaveTextContent(/\b[12]00\b/)
  })

  it('AUD-112: con dos elementos de igual nombre, el código los distingue', async () => {
    const [a, b] = rem().elementos
    api.get.mockResolvedValue(rem({ elementos: [a, { ...b, nombre: ' CABLE' }] }))
    montar()
    expect(await screen.findByText('Código 100')).toBeInTheDocument()
    expect(screen.getByText('Código 200')).toBeInTheDocument()
    expect(screen.getByRole('group', { name: '¿Cómo llegó Cable, código 100?' })).toBeInTheDocument()
  })

  it('sin firma no se envía', async () => {
    api.get.mockResolvedValue(rem())
    firma.vacia = true
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Todo llegó bien' }))
    await userEvent.click(screen.getByRole('button', { name: 'Firmar y recibir' }))
    expect(screen.getByText('Falta tu firma: dibújala con el dedo en el recuadro.')).toBeInTheDocument()
    expect(app.ejecutarAccion).not.toHaveBeenCalled()
  })

  it('AUD-128: «Lo demás llegó bien» conserva la novedad que ya se escribió', async () => {
    api.get.mockResolvedValue(rem())
    app.ejecutarAccion.mockResolvedValue({ encolada: true })
    montar()
    const tubo = await screen.findByRole('group', { name: '¿Cómo llegó Tubo?' })
    await userEvent.click(within(tubo).getByLabelText('Con novedad'))
    await userEvent.type(screen.getByLabelText(/¿Cuánto llegó\? Tubo/), '1')
    await userEvent.type(screen.getByLabelText(/¿Qué pasó\? Tubo/), 'Uno llegó roto')
    expect(screen.queryByRole('button', { name: 'Todo llegó bien' })).toBeNull()
    await userEvent.click(screen.getByRole('button', { name: 'Lo demás llegó bien' }))
    const cable = screen.getByRole('group', { name: '¿Cómo llegó Cable?' })
    expect(within(cable).getByLabelText('Recibido')).toBeChecked()
    expect(within(tubo).getByLabelText('Con novedad')).toBeChecked()
    expect(screen.getByLabelText(/¿Cuánto llegó\? Tubo/)).toHaveValue('1')
    expect(screen.getByLabelText(/¿Qué pasó\? Tubo/)).toHaveValue('Uno llegó roto')
    await userEvent.click(screen.getByRole('button', { name: 'Firmar y recibir' }))
    await waitFor(() => expect(app.ejecutarAccion).toHaveBeenCalled())
    const { elementos } = app.ejecutarAccion.mock.calls[0][0].datos
    expect(elementos.map((e) => [e.resultado, e.recibido, e.novedad])).toEqual([
      ['RECIBIDO', undefined, undefined],
      ['NOVEDAD', '1', 'Uno llegó roto'],
    ])
  })

  it('AUD-128: si a la novedad le falta algo, su aviso sigue después de «Lo demás llegó bien»', async () => {
    api.get.mockResolvedValue(rem())
    montar()
    const tubo = await screen.findByRole('group', { name: '¿Cómo llegó Tubo?' })
    await userEvent.click(within(tubo).getByLabelText('Con novedad'))
    await userEvent.click(screen.getByRole('button', { name: 'Firmar y recibir' }))
    await userEvent.click(screen.getByRole('button', { name: 'Lo demás llegó bien' }))
    expect(screen.queryByText('Toca «Recibido» o «Con novedad».')).toBeNull()
    expect(screen.getByText('Escribe qué pasó. Por ejemplo: «Llegó roto».')).toBeInTheDocument()
  })

  it('ya recibida por otra persona: lo dice y no deja firmar (P2)', async () => {
    api.get.mockResolvedValue(rem({ recepcion: { receptor_nombre: 'Ana Ruiz', recibida_en: '2030-01-06T15:00:00Z' } }))
    montar()
    expect(await screen.findByText(/Ya la recibió Ana Ruiz/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Firmar y recibir' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Soporte de recepción' })).toBeNull() // no es quien la recibió
  })

  it('#51: quien la recibió baja su soporte de recepción', async () => {
    descargar.mockResolvedValue()
    api.get.mockResolvedValue(
      rem({ recepcion: { id: 'rc1', receptor: 7, receptor_nombre: 'Yo', recibida_en: '2030-01-06T15:00:00Z' } }),
    )
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Soporte de recepción' }))
    expect(descargar).toHaveBeenCalledWith('/recepciones/rc1/pdf/', 'Soporte_recepcion.pdf')
    await userEvent.click(screen.getByRole('button', { name: 'Excel del soporte' }))
    expect(descargar).toHaveBeenCalledWith('/recepciones/rc1/excel/', 'Soporte_recepcion.xlsx')
  })

  it('sin señal: usa la copia del celular y queda en Pendientes', async () => {
    app.online = false
    app.maestros = { remisiones: [rem()] }
    app.ejecutarAccion.mockResolvedValue({ encolada: true })
    montar()
    expect(await screen.findByText('Sin señal: datos guardados en este celular.')).toBeInTheDocument()
    expect(api.get).not.toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button', { name: 'Todo llegó bien' }))
    await userEvent.click(screen.getByRole('button', { name: 'Firmar y recibir' }))
    expect(await screen.findByText(/quedó en Pendientes y se envía sola/)).toBeInTheDocument()
  })

  describe('AUD-126: qué pasó con la recepción que quedó en Pendientes', () => {
    const recepcion = { id: 'r-1', receptor: 7, receptor_nombre: 'Ana Ruiz', recibida_en: '2030-01-10T15:00:00Z' }
    // Como la cola de verdad: la acción queda guardada y la pantalla la ve en `cola`
    const firmarSinSenal = async () => {
      app.online = false
      app.maestros = { remisiones: [rem()] }
      app.ejecutarAccion.mockImplementation(async (a) => {
        app.cola = [a]
        return { encolada: true }
      })
      const vista = montar()
      await userEvent.click(await screen.findByRole('button', { name: 'Todo llegó bien' }))
      await userEvent.click(screen.getByRole('button', { name: 'Firmar y recibir' }))
      expect(await screen.findByText(/quedó en Pendientes y se envía sola/)).toBeInTheDocument()
      return vista
    }
    const cambia = (vista, parcial) => act(async () => (Object.assign(app, parcial), vista.rerender(pantalla())))

    it('vuelve la señal y se envía: cambia sola a «Recibida y firmada», con su soporte', async () => {
      const vista = await firmarSinSenal()
      api.get.mockResolvedValue(rem())
      await cambia(vista, { online: true }) // todavía está en la cola: no se adelanta
      expect(screen.getByText(/quedó en Pendientes/)).toBeInTheDocument()
      api.get.mockResolvedValue(rem({ estado: 'RECIBIDA', recepcion }))
      await cambia(vista, { cola: [] })
      expect(await screen.findByText('Recibida y firmada.')).toBeInTheDocument()
      expect(screen.queryByText(/quedó en Pendientes/)).toBeNull()
      expect(screen.getByRole('button', { name: 'Soporte de recepción' })).toBeEnabled()
    })

    it('el servidor la rechaza: dice el motivo y no dice que quedó recibida', async () => {
      const vista = await firmarSinSenal()
      api.get.mockResolvedValue(rem())
      const error = 'Ya la recibió Luis Mora el 10/01/2030 a las 10:00.'
      await cambia(vista, { online: true, cola: [{ ...app.cola[0], estado: 'rechazada', error }] })
      expect(screen.getByText(`No se pudo guardar tu recepción. Motivo: ${error}`)).toBeInTheDocument()
      expect(screen.getByText(/Tu firma no quedó en el sistema/)).toBeInTheDocument()
      expect(screen.getByRole('link', { name: 'Verla en Pendientes' })).toHaveAttribute('href', '/pendientes')
      expect(screen.queryByText(/quedó en Pendientes|Recibida y firmada/)).toBeNull()
    })

    it('se envió pero no se pudo confirmar: no lo da por hecho y vuelve a preguntar con el aviso', async () => {
      const vista = await firmarSinSenal()
      api.get.mockRejectedValue(new ApiError('Sin conexión con el servidor.', 0))
      await cambia(vista, { online: true, cola: [] })
      expect(screen.queryByText('Recibida y firmada.')).toBeNull()
      api.get.mockResolvedValue(rem({ estado: 'RECIBIDA', recepcion }))
      const detail = { tipo: 'remision.cambio', id: 'u-1' }
      await act(async () => window.dispatchEvent(new CustomEvent('ilux:aviso', { detail })))
      expect(await screen.findByText('Recibida y firmada.')).toBeInTheDocument()
    })
  })

  it('sin señal y sin copia: lo explica', async () => {
    app.online = false
    montar()
    expect(await screen.findByText(/no está guardada en el celular/)).toBeInTheDocument()
  })

  describe('AUD-119: la remisión cambia o se va la señal mientras se recibe', () => {
    const [cable, tubo] = rem().elementos
    const conSenal = (vista, online) => {
      app.online = online
      vista.rerender(pantalla())
    }
    // Sin señal, con la versión 2 guardada: el cable llegó bien y el tubo, con novedad
    const empezarSinSenal = async () => {
      app.online = false
      app.maestros = { remisiones: [rem()] }
      const vista = montar()
      await userEvent.click(await screen.findByRole('button', { name: 'Todo llegó bien' }))
      const grupo = screen.getByRole('group', { name: '¿Cómo llegó Tubo?' })
      await userEvent.click(within(grupo).getByLabelText('Con novedad'))
      await userEvent.type(screen.getByLabelText(/¿Cuánto llegó\? Tubo/), '1')
      await userEvent.type(screen.getByLabelText(/¿Qué pasó\? Tubo/), 'Uno llegó roto')
      return vista
    }

    it('vuelve la señal con otra versión: conserva lo escrito, dice qué cambió y firma la nueva', async () => {
      const vista = await empezarSinSenal()
      api.get.mockResolvedValue(
        rem({
          version: 3,
          elementos: [
            { ...cable, id: 21, cantidad: '8.00' },
            { ...tubo, id: 22 },
            { ...tubo, id: 23, material: 3, codigo: '300', nombre: 'Caja' },
          ],
        }),
      )
      conSenal(vista, true)
      expect(await screen.findByRole('heading', { name: 'Almacén cambió esta remisión' })).toBeInTheDocument()
      // Junto a la firma, para quien ya iba allá: un aviso emergente lo taparía el de «Mientras no tenías señal…»
      expect(screen.getByRole('alert')).toHaveTextContent('Revisa arriba qué cambió y firma de nuevo.')
      expect(screen.getByText(/Tu firma se borró/)).toBeInTheDocument()
      expect(screen.getByText('Almacén cambió la cantidad. Antes decía 5,25 metros.')).toBeInTheDocument()
      expect(screen.getByText('Almacén agregó este elemento.')).toBeInTheDocument()
      expect(screen.queryByText('Sin señal: datos guardados en este celular.')).toBeNull()
      expect(screen.getByLabelText(/¿Cuánto llegó\? Tubo/)).toHaveValue('1')
      expect(screen.getByLabelText(/¿Qué pasó\? Tubo/)).toHaveValue('Uno llegó roto')
      // El cable tiene otra cantidad y la caja es nueva: los dos se vuelven a preguntar
      await userEvent.click(screen.getByRole('button', { name: 'Firmar y recibir' }))
      expect(screen.getByText(/^Falta completar 2 elementos\./)).toBeInTheDocument()
      for (const n of ['Cable', 'Caja'])
        await userEvent.click(
          within(screen.getByRole('group', { name: `¿Cómo llegó ${n}?` })).getByLabelText('Recibido'),
        )
      app.ejecutarAccion.mockResolvedValue({ datos: rem({ version: 3 }) })
      await userEvent.click(screen.getByRole('button', { name: 'Firmar y recibir' }))
      await waitFor(() => expect(app.ejecutarAccion).toHaveBeenCalled())
      expect(app.ejecutarAccion.mock.calls[0][0].datos).toMatchObject({
        version: 3,
        elementos: [
          { elemento: 21, resultado: 'RECIBIDO' },
          { elemento: 22, resultado: 'NOVEDAD', recibido: '1', novedad: 'Uno llegó roto' },
          { elemento: 23, resultado: 'RECIBIDO' },
        ],
      })
    })

    it('si quitaron un elemento, muestra lo que se había escrito de él', async () => {
      const vista = await empezarSinSenal()
      api.get.mockResolvedValue(rem({ version: 3, elementos: [{ ...cable, id: 21 }] }))
      conSenal(vista, true)
      expect(await screen.findByText('Tubo. Habías escrito: «llegó 1 · Uno llegó roto»')).toBeInTheDocument()
      expect(screen.getByLabelText('Recibido')).toBeChecked() // el cable no cambió
    })

    it('vuelve la señal y la versión es la misma: no avisa nada y todo sigue igual', async () => {
      const vista = await empezarSinSenal()
      api.get.mockResolvedValue(rem())
      conSenal(vista, true)
      await waitFor(() => expect(screen.queryByText('Sin señal: datos guardados en este celular.')).toBeNull())
      expect(screen.queryByText(/Almacén cambió/)).toBeNull()
      expect(screen.getByLabelText(/¿Qué pasó\? Tubo/)).toHaveValue('Uno llegó roto')
    })

    it('se va la señal y no está guardada en el celular: el formulario sigue abierto', async () => {
      api.get.mockResolvedValue(rem())
      const vista = montar()
      await userEvent.click((await screen.findAllByLabelText('Con novedad'))[1])
      await userEvent.type(screen.getByLabelText(/¿Qué pasó\? Tubo/), 'Uno llegó roto')
      conSenal(vista, false)
      await new Promise((r) => setTimeout(r)) // la pantalla decide con qué copia sigue
      expect(screen.queryByText(/no está guardada en el celular/)).toBeNull()
      expect(screen.getByLabelText(/¿Qué pasó\? Tubo/)).toHaveValue('Uno llegó roto')
    })

    it('sin señal y sin copia: al volver la señal abre la remisión', async () => {
      app.online = false
      const vista = montar()
      await screen.findByText(/no está guardada en el celular/)
      api.get.mockResolvedValue(rem())
      conSenal(vista, true)
      expect(await screen.findByRole('heading', { name: 'Cable' })).toBeInTheDocument()
    })
  })

  describe('AUD-125: con señal, almacén cambia la remisión mientras se recibe', () => {
    const [cable, tubo] = rem().elementos
    const nueva = () =>
      rem({
        version: 3,
        elementos: [
          { ...cable, id: 21, cantidad: '8.00' },
          { ...tubo, id: 22 },
        ],
      })
    const aviso = (id = 'u-1') =>
      act(async () => {
        window.dispatchEvent(new CustomEvent('ilux:aviso', { detail: { tipo: 'remision.cambio', id } }))
      })
    // Con señal y la versión 2 a la vista: el cable llegó bien y el tubo, con novedad
    const llenar = async () => {
      api.get.mockResolvedValue(rem())
      montar()
      await userEvent.click(await screen.findByRole('button', { name: 'Todo llegó bien' }))
      const grupo = screen.getByRole('group', { name: '¿Cómo llegó Tubo?' })
      await userEvent.click(within(grupo).getByLabelText('Con novedad'))
      await userEvent.type(screen.getByLabelText(/¿Cuánto llegó\? Tubo/), '1')
      await userEvent.type(screen.getByLabelText(/¿Qué pasó\? Tubo/), 'Uno llegó roto')
    }
    const seAvisaYSigueLoEscrito = async () => {
      expect(await screen.findByRole('heading', { name: 'Almacén cambió esta remisión' })).toBeInTheDocument()
      expect(screen.getByRole('alert')).toHaveTextContent('Revisa arriba qué cambió y firma de nuevo.')
      expect(screen.getByText('Almacén cambió la cantidad. Antes decía 5,25 metros.')).toBeInTheDocument()
      expect(screen.getByLabelText(/¿Qué pasó\? Tubo/)).toHaveValue('Uno llegó roto')
    }
    const firmar = () => userEvent.click(screen.getByRole('button', { name: 'Firmar y recibir' }))

    it('llega el aviso en vivo: dice qué cambió, conserva lo escrito y pide firmar de nuevo', async () => {
      await llenar()
      api.get.mockResolvedValue(nueva())
      await aviso()
      await seAvisaYSigueLoEscrito()
      expect(app.ejecutarAccion).not.toHaveBeenCalled()
    })

    it('el aviso no llegó: se revisa antes de enviar, no se envía la versión vieja y se firma la nueva', async () => {
      await llenar()
      api.get.mockResolvedValue(nueva())
      await firmar()
      await seAvisaYSigueLoEscrito()
      expect(app.ejecutarAccion).not.toHaveBeenCalled()
      const grupo = screen.getByRole('group', { name: '¿Cómo llegó Cable?' })
      await userEvent.click(within(grupo).getByLabelText('Recibido'))
      app.ejecutarAccion.mockResolvedValue({ datos: nueva() })
      await firmar()
      expect(await screen.findByText('Recibida y firmada.')).toBeInTheDocument()
      expect(app.ejecutarAccion).toHaveBeenCalledTimes(1)
      expect(app.ejecutarAccion.mock.calls[0][0].datos.version).toBe(3)
    })

    it('la anularon mientras tanto: lo dice y no se envía', async () => {
      await llenar()
      api.get.mockResolvedValue(rem({ no_recibible: 'Esta remisión fue anulada: no se recibe.' }))
      await firmar()
      expect(await screen.findByRole('alert')).toHaveTextContent('Esta remisión fue anulada: no se recibe.')
      expect(app.ejecutarAccion).not.toHaveBeenCalled()
    })

    it('la revisión no responde: se envía igual, con la versión que se firmó', async () => {
      await llenar()
      api.get.mockRejectedValue(new ApiError('Sin conexión con el servidor.', 0))
      app.ejecutarAccion.mockResolvedValue({ encolada: true })
      await firmar()
      expect(await screen.findByText(/quedó en Pendientes/)).toBeInTheDocument()
      expect(app.ejecutarAccion.mock.calls[0][0].datos.version).toBe(2)
    })

    it('el aviso es de otra remisión o de la misma versión: todo sigue igual', async () => {
      await llenar()
      api.get.mockClear()
      await aviso('u-2')
      expect(api.get).not.toHaveBeenCalled()
      await aviso()
      expect(api.get).toHaveBeenCalledTimes(1)
      expect(screen.queryByText(/Almacén cambió/)).toBeNull()
      expect(screen.getByLabelText(/¿Qué pasó\? Tubo/)).toHaveValue('Uno llegó roto')
    })
  })

  describe('AUD-129: lo marcado sigue ahí al volver', () => {
    const SIGUE = 'Seguimos donde ibas. Falta firmar.'
    const marcar = async () => {
      const cable = await screen.findByRole('group', { name: '¿Cómo llegó Cable?' })
      await userEvent.click(within(cable).getByLabelText('Recibido'))
      const tubo = screen.getByRole('group', { name: '¿Cómo llegó Tubo?' })
      await userEvent.click(within(tubo).getByLabelText('Con novedad'))
      await userEvent.type(screen.getByLabelText(/¿Cuánto llegó\? Tubo/), '1')
      await userEvent.type(screen.getByLabelText(/¿Qué pasó\? Tubo/), 'Uno llegó roto')
    }
    const sigueLoEscrito = async () => {
      expect(await screen.findByLabelText(/¿Qué pasó\? Tubo/)).toHaveValue('Uno llegó roto')
      expect(screen.getByLabelText(/¿Cuánto llegó\? Tubo/)).toHaveValue('1')
    }
    const enElCelular = () => leerDato('a_medias_7_recibir_u-1')

    it.each([true, false])('salir de la pantalla y volver, con señal: %s', async (online) => {
      app.online = online
      app.maestros = { remisiones: [rem()] }
      api.get.mockResolvedValue(rem())
      const { unmount } = montar()
      await marcar()
      expect(screen.queryByText(SIGUE)).toBeNull()
      unmount()
      montar()
      await sigueLoEscrito()
      expect(screen.getByText(SIGUE)).toBeInTheDocument()
      const cable = screen.getByRole('group', { name: '¿Cómo llegó Cable?' })
      expect(within(cable).getByLabelText('Recibido')).toBeChecked()
      expect(JSON.stringify(await enElCelular())).not.toContain('FIRMA') // la firma no se guarda
    })

    it('recargar sin señal: la remisión sale de la copia aunque el paquete no la tenga', async () => {
      api.get.mockResolvedValue(rem())
      const { unmount } = montar()
      await marcar()
      unmount()
      app.online = false
      montar()
      await sigueLoEscrito()
    })

    it('recargar sin señal y sin nada marcado: la busca en el paquete guardado, no dice que falta', async () => {
      await guardarDato('paquete', { remisiones: [rem()] })
      app.online = false
      montar()
      expect(await screen.findByRole('button', { name: 'Todo llegó bien' })).toBeInTheDocument()
    })

    it('si almacén la cambió mientras tanto, sale el aviso de siempre con lo escrito', async () => {
      api.get.mockResolvedValue(rem())
      const { unmount } = montar()
      await marcar()
      unmount()
      const elementos = rem().elementos.map((e) => ({ ...e, id: e.id + 10, cantidad: '4' }))
      api.get.mockResolvedValue(rem({ version: 3, elementos }))
      const { unmount: otraVez } = montar()
      await sigueLoEscrito()
      expect(screen.getByRole('heading', { name: 'Almacén cambió esta remisión' })).toBeInTheDocument()
      expect(screen.queryByText(SIGUE)).toBeNull()
      const cable = screen.getByRole('group', { name: '¿Cómo llegó Cable?' })
      expect(within(cable).getByLabelText('Recibido')).not.toBeChecked() // «Recibido» era con la otra cantidad
      otraVez()
      montar() // y si vuelve a salir, el aviso no se pierde
      expect(await screen.findByRole('heading', { name: 'Almacén cambió esta remisión' })).toBeInTheDocument()
    })

    it('otra persona en el mismo celular no ve lo que marcó la primera', async () => {
      api.get.mockResolvedValue(rem())
      const { unmount } = montar()
      await marcar()
      unmount()
      app.user = { id: 8 }
      montar()
      await screen.findByRole('group', { name: '¿Cómo llegó Tubo?' })
      expect(screen.queryByLabelText(/¿Qué pasó\? Tubo/)).toBeNull()
      expect(screen.queryByText(SIGUE)).toBeNull()
    })

    it.each([[{ datos: rem({ recepcion: { receptor: 7, receptor_nombre: 'Ana' } }) }], [{ encolada: true }]])(
      'no queda nada después de firmar (%#)',
      async (respuesta) => {
        api.get.mockResolvedValue(rem())
        app.ejecutarAccion.mockResolvedValue(respuesta)
        montar()
        await marcar()
        expect(await enElCelular()).not.toBeNull()
        await userEvent.click(screen.getByRole('button', { name: 'Firmar y recibir' }))
        await screen.findByText(/Recibida y firmada|quedó en Pendientes/)
        expect(await enElCelular()).toBeNull()
      },
    )

    it('tampoco si ya no se puede recibir, ni al cerrar sesión con la pantalla abierta', async () => {
      api.get.mockResolvedValue(rem())
      const { unmount } = montar()
      await marcar()
      unmount()
      api.get.mockResolvedValue(rem({ no_recibible: 'Esta remisión fue anulada: no se recibe.' }))
      const { unmount: cerrar } = montar()
      await screen.findByText(/fue anulada/)
      await waitFor(async () => expect(await enElCelular()).toBeNull())
      cerrar()
      api.get.mockResolvedValue(rem())
      montar()
      await marcar()
      await borrarAlSalir(7)
      await userEvent.type(screen.getByLabelText(/¿Qué pasó\? Tubo/), ' y otro torcido')
      expect(await enElCelular()).toBeNull()
    })

    it('si el celular no deja guardar, se recibe como siempre', async () => {
      const falla = vi.spyOn(IDBDatabase.prototype, 'transaction').mockImplementation(() => {
        throw new Error('sin espacio')
      })
      try {
        api.get.mockResolvedValue(rem())
        app.ejecutarAccion.mockResolvedValue({ encolada: true })
        montar()
        await marcar()
        await userEvent.click(screen.getByRole('button', { name: 'Firmar y recibir' }))
        expect(await screen.findByText(/quedó en Pendientes/)).toBeInTheDocument()
      } finally {
        falla.mockRestore()
      }
    })
  })

  it('un QR que no es de una remisión muestra el error del servidor', async () => {
    api.get.mockRejectedValue(new ApiError('Ese código no corresponde a una remisión.', 404, 'not_found'))
    montar()
    expect(await screen.findByText('Ese código no corresponde a una remisión.')).toBeInTheDocument()
  })
})
