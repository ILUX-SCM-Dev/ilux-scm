import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

// Panel de proyectos y clientes (#65). La API y el contexto se reemplazan por unos de prueba.
const avisar = vi.fn()
const cargarMaestros = vi.fn()
vi.mock('../contexto.jsx', () => ({ useApp: () => ({ avisar, cargarMaestros }) }))

const clientes = [
  { id: 1, nombre: 'Cliente Uno', nit: '900', archivado: false, proyectos_activos: 1 },
  { id: 2, nombre: 'Cliente Dos', nit: '', archivado: false, proyectos_activos: 0 },
]
const proyectos = [
  {
    id: 7,
    nombre: 'Obra norte',
    codigo: 'P-1',
    cliente: 1,
    cliente_nombre: 'Cliente Uno',
    archivado: false,
    version: 3,
  },
]
const api = {
  get: vi.fn((ruta) => Promise.resolve(ruta.startsWith('/clientes/') ? clientes : proyectos)),
  post: vi.fn(() => Promise.resolve({})),
  patch: vi.fn(() => Promise.resolve({})),
  del: vi.fn(() => Promise.resolve(null)),
}
vi.mock('../api.js', () => ({ api }))

const { default: Proyectos } = await import('./Proyectos.jsx')

describe('Proyectos y clientes', () => {
  beforeEach(() => vi.clearAllMocks())

  it('el número del proyecto no se parte en los guiones (AUD-111)', async () => {
    render(<Proyectos />)
    expect(await screen.findByText('P-1')).toHaveClass('sin-corte')
  })

  it('lista proyectos con su cliente y crea uno eligiendo el cliente de la lista', async () => {
    render(<Proyectos />)
    expect(await screen.findByText('Obra norte')).toBeInTheDocument()
    const crear = screen.getByRole('button', { name: /Crear proyecto/ })
    await userEvent.type(screen.getByLabelText(/Nombre del proyecto/), 'Obra sur')
    expect(crear).toBeDisabled() // falta el cliente
    await userEvent.type(screen.getAllByRole('combobox', { name: /Cliente/ })[0], 'dos')
    await userEvent.click(await screen.findByRole('option', { name: /Cliente Dos/ }))
    await userEvent.click(crear)
    await waitFor(() =>
      expect(api.post).toHaveBeenCalledWith('/proyectos/', { nombre: 'Obra sur', codigo: '', cliente: 2 }),
    )
    expect(cargarMaestros).toHaveBeenCalled()
  })

  it('archiva en vez de borrar y no deja archivar un cliente con proyectos activos', async () => {
    render(<Proyectos />)
    await screen.findByText('Obra norte')
    const botones = screen.getAllByRole('button', { name: 'Archivar' })
    await userEvent.click(botones[0])
    expect(api.patch).toHaveBeenCalledWith('/proyectos/7/', { archivado: true, version: 3 })
    expect(botones[1]).toBeDisabled() // Cliente Uno tiene un proyecto activo
    expect(botones[2]).toBeEnabled()
  })

  it('eliminar (18 dic): pide confirmar; un cliente con proyectos no se elimina; si ya se usó, avisa', async () => {
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    render(<Proyectos />)
    await screen.findByText('Obra norte')
    const eliminar = screen.getAllByRole('button', { name: 'Eliminar' })
    expect(eliminar[1]).toBeDisabled() // Cliente Uno tiene un proyecto
    api.del.mockRejectedValueOnce(
      Object.assign(new Error('Este proyecto ya se usó… Archívalo'), { codigo: 'con_historial' }),
    )
    await userEvent.click(eliminar[0])
    expect(api.del).toHaveBeenCalledWith('/proyectos/7/')
    await waitFor(() => expect(avisar).toHaveBeenCalledWith('Este proyecto ya se usó… Archívalo', 'error'))
    await userEvent.click(eliminar[2])
    expect(api.del).toHaveBeenCalledWith('/clientes/2/')
  })
})

describe('El error de «Nuevo proyecto» se quita solo (#338)', () => {
  beforeEach(() => vi.clearAllMocks())
  const texto = 'Ya hay un proyecto con ese número.'
  const fallar = async () => {
    api.post.mockRejectedValueOnce(new Error(texto))
    render(<Proyectos />)
    await screen.findByText('Obra norte') // la lista de proyectos llega después que la de clientes
    await userEvent.type(screen.getByLabelText(/Nombre del proyecto/), 'Obra sur')
    await userEvent.type(screen.getByLabelText(/Número del proyecto/), 'P-1')
    await userEvent.type(screen.getAllByRole('combobox', { name: /Cliente/ })[0], 'dos')
    await userEvent.click(await screen.findByRole('option', { name: /Cliente Dos/ }))
    await userEvent.click(screen.getByRole('button', { name: /Crear proyecto/ }))
    expect(await screen.findByRole('alert')).toHaveTextContent(texto)
  }

  it('al corregir un campo, sin perder lo demás', async () => {
    await fallar()
    await userEvent.type(screen.getByLabelText(/Número del proyecto/), '0')
    expect(screen.queryByText(texto)).toBeNull()
    expect(screen.getByLabelText(/Nombre del proyecto/)).toHaveValue('Obra sur')
  })

  it('al completar otra acción', async () => {
    await fallar()
    await userEvent.click(screen.getAllByRole('button', { name: /^Archivar/ })[0])
    await waitFor(() => expect(screen.queryByText(texto)).toBeNull())
  })

  it('si la otra acción falla, el error sigue', async () => {
    await fallar()
    api.patch.mockRejectedValueOnce(new Error('No se pudo.'))
    await userEvent.click(screen.getAllByRole('button', { name: /^Archivar/ })[0])
    await waitFor(() => expect(avisar).toHaveBeenCalledWith('No se pudo.', 'error'))
    expect(screen.getByText(texto)).toBeInTheDocument()
  })
})

describe('Editar debajo de la fila (AUD-123)', () => {
  const sur = { ...proyectos[0], id: 8, nombre: 'Obra sur', codigo: '', version: 1 }
  let listaProyectos
  let listaClientes
  let confirmar
  beforeEach(() => {
    vi.clearAllMocks()
    listaProyectos = [proyectos[0], sur]
    listaClientes = clientes.map((c) => ({ ...c, version: 5 }))
    api.get.mockImplementation((ruta) => {
      const uno = ruta.match(/^\/(cliente|proyecto)s\/(\d+)\/$/)
      const lista = ruta.startsWith('/clientes/') ? listaClientes : listaProyectos
      return Promise.resolve(uno ? lista.find((x) => x.id === Number(uno[2])) : lista)
    })
    confirmar = vi.spyOn(window, 'confirm').mockReturnValue(true)
  })
  const fila = (nombre) => screen.getAllByText(nombre).at(-1).closest('tr')
  const boton = (nombre) => within(fila(nombre)).getByRole('button', { name: 'Editar' })
  const form = (titulo) => screen.getByRole('form', { name: titulo })
  const enLista = (tabla, nombre) => within(screen.getByRole('region', { name: tabla })).queryByText(nombre)
  async function montar() {
    render(<Proyectos />)
    await screen.findByText('Obra sur')
    await screen.findByText('Cliente Dos')
  }

  it('un proyecto se edita bajo su fila, resaltada, con el cursor en el nombre', async () => {
    await montar()
    await userEvent.click(boton('Obra sur'))
    const f = form('Editar proyecto: Obra sur')
    expect(fila('Obra sur').nextElementSibling).toContainElement(f)
    expect(fila('Obra sur')).toHaveClass('fila-activa')
    expect(fila('Obra norte')).not.toHaveClass('fila-activa')
    expect(within(f).getByLabelText(/^Nombre/)).toHaveFocus()
  })

  it('un cliente se edita bajo su fila; Enter guarda el cambio y no crea otro cliente', async () => {
    await montar()
    // Con algo escrito en «Crear cliente»: antes la tabla estaba dentro de ese formulario
    await userEvent.type(screen.getByLabelText(/Nombre del cliente/), 'Otro')
    await userEvent.click(boton('Cliente Dos'))
    const f = form('Editar cliente: Cliente Dos')
    expect(fila('Cliente Dos').nextElementSibling).toContainElement(f)
    expect(f.parentElement.closest('form')).toBeNull() // no hay un formulario dentro de otro
    await userEvent.type(within(f).getByLabelText('NIT'), '901{Enter}')
    expect(api.patch).toHaveBeenCalledWith('/clientes/2/', { nombre: 'Cliente Dos', nit: '901', version: 5 })
    await waitFor(() => expect(screen.queryByRole('form', { name: /^Editar/ })).toBeNull())
    expect(api.post).not.toHaveBeenCalled()
    expect(boton('Cliente Dos')).toHaveFocus()
    expect(screen.getByLabelText(/Nombre del cliente/)).toHaveValue('Otro')
  })

  it('cancelar no guarda y devuelve el cursor a la misma fila', async () => {
    await montar()
    await userEvent.click(boton('Obra sur'))
    await userEvent.type(document.activeElement, ' 2')
    await userEvent.click(screen.getByRole('button', { name: 'Cancelar' }))
    expect(api.patch).not.toHaveBeenCalled()
    expect(boton('Obra sur')).toHaveFocus()
  })

  it('uno a la vez: con cambios sin guardar pregunta antes de descartarlos', async () => {
    await montar()
    await userEvent.click(boton('Obra norte'))
    await userEvent.click(boton('Obra sur')) // sin cambios no pregunta
    expect(confirmar).not.toHaveBeenCalled()
    await userEvent.type(document.activeElement, ' 2')
    confirmar.mockReturnValue(false)
    await userEvent.click(boton('Cliente Dos'))
    expect(confirmar).toHaveBeenCalledWith(expect.stringMatching(/«Obra sur».*«Cliente Dos»/))
    expect(within(form('Editar proyecto: Obra sur')).getByLabelText(/^Nombre/)).toHaveValue('Obra sur 2')
    confirmar.mockReturnValue(true)
    await userEvent.click(boton('Cliente Dos'))
    expect(screen.getAllByRole('form', { name: /^Editar/ })).toEqual([form('Editar cliente: Cliente Dos')])
  })

  it('si el servidor lo rechaza, el error sale en el formulario con lo escrito', async () => {
    api.patch.mockRejectedValueOnce(new Error('Ya existe un proyecto con ese número.'))
    await montar()
    await userEvent.click(boton('Obra sur'))
    const f = form('Editar proyecto: Obra sur')
    await userEvent.type(within(f).getByLabelText(/^Número/), 'P-1{Enter}')
    expect(await within(f).findByRole('alert')).toHaveTextContent('Ya existe un proyecto con ese número.')
    expect(within(f).getByLabelText(/^Número/)).toHaveValue('P-1')
    await userEvent.type(within(f).getByLabelText(/^Número/), '0') // al corregir se quita
    expect(within(f).queryByRole('alert')).toBeNull()
  })

  it('si otra persona lo cambió (409), recarga lo último, dice qué quedó y no pisa nada sin avisar', async () => {
    await montar()
    await userEvent.click(boton('Cliente Dos'))
    const f = form('Editar cliente: Cliente Dos')
    api.patch.mockImplementationOnce(() => {
      listaClientes = [clientes[0], { ...clientes[1], nombre: 'Cliente Dos SAS', nit: '777', version: 6 }]
      return Promise.reject(Object.assign(new Error('Otra persona la cambió'), { status: 409, codigo: 'version' }))
    })
    await userEvent.type(within(f).getByLabelText('NIT'), '901{Enter}')
    const aviso = await within(f).findByRole('alert')
    expect(aviso).toHaveTextContent('Ahora dice: nombre «Cliente Dos SAS» y NIT «777»')
    expect(enLista('Clientes', 'Cliente Dos SAS')).toBeInTheDocument() // lo último, a la vista en su fila
    expect(within(f).getByLabelText('NIT')).toHaveValue('901')
    await userEvent.click(within(f).getByRole('button', { name: 'Guardar' }))
    expect(api.patch).toHaveBeenLastCalledWith('/clientes/2/', { nombre: 'Cliente Dos', nit: '901', version: 6 })
  })

  it('AUD-141: el buscador tiene su nombre a la vista', async () => {
    await montar()
    expect(screen.getByText('Buscar proyecto')).toContainElement(screen.getByLabelText('Buscar proyecto'))
  })

  it('si la fila sale de la lista al buscar, no se pierde lo escrito ni el cursor de la búsqueda', async () => {
    await montar()
    await userEvent.click(boton('Obra sur'))
    await userEvent.type(document.activeElement, ' 2')
    listaProyectos = [proyectos[0]]
    const buscar = screen.getByLabelText('Buscar proyecto')
    await userEvent.type(buscar, 'norte')
    await waitFor(() => expect(enLista('Proyectos', 'Obra sur')).toBeNull())
    const f = form('Editar proyecto: Obra sur')
    expect(within(f).getByLabelText(/^Nombre/)).toHaveValue('Obra sur 2')
    expect(f).toHaveTextContent('Ya no sale en la lista de abajo')
    expect(buscar).toHaveFocus()
    await userEvent.click(within(f).getByRole('button', { name: 'Guardar' }))
    expect(api.patch).toHaveBeenCalledWith('/proyectos/8/', {
      nombre: 'Obra sur 2',
      codigo: '',
      cliente: 1,
      version: 1,
    })
  })

  it('si un aviso en vivo la saca de la lista, se sigue escribiendo donde iba', async () => {
    await montar()
    await userEvent.click(boton('Obra sur'))
    const nombre = within(form('Editar proyecto: Obra sur')).getByLabelText(/^Nombre/)
    await userEvent.type(nombre, ' 2')
    listaProyectos = [proyectos[0]]
    act(() => {
      window.dispatchEvent(new CustomEvent('ilux:aviso', { detail: { tipo: 'proyectos.cambio', id: '*' } }))
    })
    await waitFor(() => expect(enLista('Proyectos', 'Obra sur')).toBeNull())
    expect(nombre).toBeInTheDocument()
    expect(nombre).toHaveFocus()
    await userEvent.keyboard('3')
    expect(nombre).toHaveValue('Obra sur 23')
  })

  it('si la lista de arriba crece y empuja el formulario fuera de la vista, se vuelve a mostrar', async () => {
    await montar()
    await userEvent.click(boton('Cliente Dos'))
    const f = form('Editar cliente: Cliente Dos')
    f.scrollIntoView = vi.fn()
    let arriba = 100
    f.getBoundingClientRect = () => ({ top: arriba, bottom: arriba + 200 })
    await userEvent.type(document.activeElement, 'x')
    expect(f.scrollIntoView).not.toHaveBeenCalled()
    arriba = 5000 // lo que hace el navegador cuando llegan más proyectos
    listaProyectos = [...listaProyectos, { ...sur, id: 9, nombre: 'Obra nueva' }]
    act(() => {
      window.dispatchEvent(new CustomEvent('ilux:aviso', { detail: { tipo: 'proyectos.cambio', id: '*' } }))
    })
    await waitFor(() => expect(f.scrollIntoView).toHaveBeenCalledWith({ block: 'nearest' }))
  })
})
