import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api.js'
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
}))
vi.mock('../contexto.jsx', () => ({ useApp: () => app }))
const { api, descargar } = vi.hoisted(() => ({ api: { get: vi.fn() }, descargar: vi.fn() }))
vi.mock('../api.js', async (orig) => ({ ...(await orig()), api, descargar }))
const { default: RecibirRemision } = await import('./RecibirRemision.jsx')

const montar = () =>
  render(
    <MemoryRouter>
      <RecibirRemision token="u-1:firma" />
    </MemoryRouter>,
  )

beforeEach(() => {
  vi.clearAllMocks()
  app.online = true
  app.maestros = { remisiones: [] }
  firma.vacia = false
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
    expect(screen.getAllByText('Marca si llegó bien o con novedad.')).toHaveLength(2)
    await userEvent.click(screen.getByRole('button', { name: 'Todo llegó bien' }))
    const tubo = screen.getByRole('group', { name: 'Resultado de 200' })
    await userEvent.click(within(tubo).getByLabelText('Con novedad'))
    await userEvent.type(screen.getByLabelText(/Cantidad que llegó de 200/), '1.5')
    await userEvent.click(screen.getByRole('button', { name: 'Firmar y recibir' }))
    expect(await screen.findByText('Describe la novedad.')).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText(/Novedad de 200/), 'Uno llegó roto')
    await userEvent.click(screen.getByRole('button', { name: 'Firmar y recibir' }))
    expect(await screen.findByText('En UND la cantidad es entera.')).toBeInTheDocument()
    await userEvent.clear(screen.getByLabelText(/Cantidad que llegó de 200/))
    await userEvent.type(screen.getByLabelText(/Cantidad que llegó de 200/), '1')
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

  it('sin firma no se envía', async () => {
    api.get.mockResolvedValue(rem())
    firma.vacia = true
    montar()
    await userEvent.click(await screen.findByRole('button', { name: 'Todo llegó bien' }))
    await userEvent.click(screen.getByRole('button', { name: 'Firmar y recibir' }))
    expect(screen.getByText('Firma en el recuadro.')).toBeInTheDocument()
    expect(app.ejecutarAccion).not.toHaveBeenCalled()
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

  it('sin señal y sin copia: lo explica', async () => {
    app.online = false
    montar()
    expect(await screen.findByText(/no está guardada en el celular/)).toBeInTheDocument()
  })

  it('un QR que no es de una remisión muestra el error del servidor', async () => {
    api.get.mockRejectedValue(new ApiError('Ese código no corresponde a una remisión.', 404, 'not_found'))
    montar()
    expect(await screen.findByText('Ese código no corresponde a una remisión.')).toBeInTheDocument()
  })
})
