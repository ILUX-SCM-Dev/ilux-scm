import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const avisar = vi.fn()
vi.mock('../contexto.jsx', () => ({
  useApp: () => ({
    avisar,
    cargarEmpresa: vi.fn(),
    cargarMaestros: vi.fn(),
    empresa: { nombre: 'Demo', tiene_logo: true },
  }),
}))
const api = { get: vi.fn(), patch: vi.fn(), post: vi.fn(), del: vi.fn(), reemplazar: vi.fn() }
vi.mock('../api.js', () => ({ api, descargar: vi.fn() }))
const { ConfigEmpresa, Unidades } = await import('./ConfigEmpresa.jsx')

const config = (extra = {}) => ({
  nombre: 'Demo',
  nit: '900',
  direccion: 'Calle 1',
  telefono: '111',
  correo: '',
  color_principal: '#FFCC00',
  formato_remision_codigo: '',
  formato_remision_version: '',
  formato_remision_vigencia: null,
  formato_solicitud_codigo: '',
  formato_solicitud_version: '',
  formato_solicitud_vigencia: null,
  formato_recepcion_codigo: '',
  formato_recepcion_version: '',
  formato_recepcion_vigencia: null,
  prefijo_solicitud: 'SOL',
  digitos_remision: 4,
  sesion_horas: 12,
  solicitud_reinicia_anual: true,
  aprobacion_cliente_con_cotizacion: false,
  remision_manual: false,
  tiene_logo: true,
  version: 5,
  ...extra,
})
let guardada, unidades
beforeEach(() => {
  vi.clearAllMocks()
  guardada = config()
  unidades = [
    { id: 1, codigo: 'KG', nombre: 'Kilo', admite_decimales: true, activa: true },
    { id: 2, codigo: 'CJ', nombre: 'Caja', admite_decimales: false, activa: false },
  ]
  api.get.mockImplementation((ruta) =>
    ruta === '/configuracion/'
      ? Promise.resolve(guardada)
      : ruta.startsWith('/unidades/')
        ? Promise.resolve(unidades)
        : Promise.reject(new Error('sin números')),
  )
  api.patch.mockImplementation((ruta, d) => Promise.resolve({ ...guardada, ...d }))
})
const boton = (name) => screen.getByRole('button', { name })
const escribir = async (campo, texto) => {
  await userEvent.clear(screen.getByLabelText(campo))
  await userEvent.type(screen.getByLabelText(campo), texto)
}

describe('AUD-142: configuración de la empresa', () => {
  it('«Quitar logo» pregunta antes; «Cancelar» no quita nada', async () => {
    api.del.mockResolvedValue({ tiene_logo: false, version: 6 })
    render(<ConfigEmpresa />)
    await userEvent.click(await screen.findByRole('button', { name: 'Quitar logo' }))
    expect(screen.getByRole('dialog')).toHaveTextContent('Los documentos ya emitidos no cambian')
    await userEvent.click(boton('Cancelar'))
    expect(api.del).not.toHaveBeenCalled()
    await userEvent.click(boton('Quitar logo'))
    await userEvent.click(boton('Sí, quitar el logo'))
    expect(api.del).toHaveBeenCalledWith('/configuracion/logo/')
    await waitFor(() => expect(screen.queryByRole('button', { name: 'Quitar logo' })).toBeNull())
  })

  it('si otra persona guardó primero, no se pierde lo escrito y dice qué cambió', async () => {
    render(<ConfigEmpresa />)
    await screen.findByLabelText('Teléfono')
    await escribir('Teléfono', '333')
    await escribir('Dirección', 'Calle 9')
    guardada = config({ telefono: '222', nit: '901', version: 6 })
    api.patch.mockRejectedValueOnce(Object.assign(new Error('cambió'), { status: 409 }))
    await userEvent.click(boton('Guardar configuración'))

    const aviso = await screen.findByRole('alert')
    expect(aviso).toHaveTextContent('Lo que escribiste sigue aquí')
    expect(
      within(aviso)
        .getAllByRole('listitem')
        .map((l) => l.textContent),
    ).toEqual(['NIT: ahora dice «901».', 'Teléfono: la otra persona puso «222» y tú pusiste «333».'])
    expect(screen.getByLabelText('Teléfono')).toHaveValue('333')
    expect(screen.getByLabelText('Dirección')).toHaveValue('Calle 9')
    expect(screen.getByLabelText('NIT')).toHaveValue('901')

    await userEvent.click(boton('Guardar configuración'))
    expect(api.patch).toHaveBeenLastCalledWith('/configuracion/', {
      telefono: '333',
      direccion: 'Calle 9',
      version: 6,
    })
    await waitFor(() => expect(screen.queryByRole('alert')).toBeNull())
  })

  it('cambiar el logo no esconde que otra persona guardó: la versión vieja se conserva', async () => {
    api.reemplazar.mockResolvedValue({ tiene_logo: true, version: 8 })
    const { container } = render(<ConfigEmpresa />)
    await screen.findByLabelText('Teléfono')
    await userEvent.upload(
      container.querySelector('input[type=file]'),
      new File(['x'], 'logo.png', { type: 'image/png' }),
    )
    await escribir('Teléfono', '333')
    await userEvent.click(boton('Guardar configuración'))
    expect(api.patch).toHaveBeenCalledWith('/configuracion/', { telefono: '333', version: 5 })
  })
})

describe('AUD-142: unidades', () => {
  it('se nota cuáles están desactivadas', async () => {
    render(<Unidades />)
    const fila = (await screen.findByText('Caja')).closest('tr')
    expect(fila).toHaveTextContent('Desactivada')
    expect(fila).toHaveClass('fila-inactiva')
    expect(screen.getByText('Kilo').closest('tr')).not.toHaveTextContent('Desactivada')
  })

  it.each([
    [
      'Decimales',
      () => within(screen.getByText('Kilo').closest('tr')).getByRole('checkbox'),
      'Sí, solo enteras',
      { admite_decimales: false },
      /sin decimales/,
    ],
    ['Desactivar', () => boton('Desactivar'), 'Sí, desactivar', { activa: false }, /quedó desactivada/],
    ['Activar', () => boton('Activar'), 'Sí, activar', { activa: true }, /quedó activa/],
  ])('«%s» pregunta antes y dice qué quedó', async (_, control, si, datos, quedo) => {
    render(<Unidades />)
    await screen.findByText('Kilo')
    await userEvent.click(control())
    await userEvent.click(boton('Cancelar'))
    expect(api.patch).not.toHaveBeenCalled()
    await userEvent.click(control())
    await userEvent.click(boton(si))
    expect(api.patch).toHaveBeenCalledWith(expect.stringMatching(/^\/unidades\/\d\/$/), datos)
    expect(avisar).toHaveBeenCalledWith(expect.stringMatching(quedo))
  })
})
