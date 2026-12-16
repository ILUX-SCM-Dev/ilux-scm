import { describe, expect, it } from 'vitest'
import { accionEnviar, accionGuardar } from './acciones.js'
import { desdeApi, faltantes, solicitudVacia } from './formulario.js'

describe('acciones de la solicitud para la cola (#31)', () => {
  it('predice la versión: crear → 1, editar v → v+1, enviar v → v+1', () => {
    const f = solicitudVacia()
    const c = accionGuardar(f, 5)
    expect([c.accion.tipo, c.accion.metodo, c.accion.datos.id, c.version]).toEqual(['solicitud.crear', 'POST', f.id, 1])
    const e = accionGuardar({ ...f, version: 1 }, 5)
    expect([e.accion.metodo, e.accion.ruta, e.accion.datos.version, e.version]).toEqual([
      'PATCH',
      `/solicitudes/${f.id}/`,
      1,
      2,
    ])
    const s = accionEnviar({ ...f, version: 2 }, 5)
    expect([s.accion.ruta, s.accion.datos, s.version]).toEqual([`/solicitudes/${f.id}/enviar/`, { version: 2 }, 3])
    expect(new Set([c.accion.id, e.accion.id, s.accion.id]).size).toBe(3) // cada acción con su UUID
  })

  it('lo que falta para enviar', () => {
    expect(faltantes(solicitudVacia())).toEqual(['el proyecto', 'la fecha requerida', 'al menos un elemento'])
  })

  it('abre una solicitud de la API en el formulario', () => {
    const f = desdeApi(
      {
        id: 'u1',
        numero: 'SOL-1',
        estado: 'DEVUELTA',
        version: 4,
        proyecto: 7,
        fecha_requerida: '2030-01-01',
        numero_servicio: 12,
        numero_cotizacion_interna: '0045',
        tipo_material: true,
        actividades: [],
        observaciones: 'x',
        elementos: [{ material: 2, codigo: '200', nombre: 'Tornillo', unidad: 'UND', cantidad: '10.00' }],
        horas: '1.50',
        tecnicos: 2,
        vehiculo_empresa: true,
        viaticos: false,
        devoluciones: [{ comentario: 'c' }],
      },
      [{ id: 2, admite_decimales: false }],
    )
    expect(f).toMatchObject({
      id: 'u1',
      version: 4,
      numero_cotizacion_interna: 45,
      actividades: [''],
      horas: 1.5,
      tecnicos: 2,
      sinGuardar: false,
      elementos: [{ material: 2, cantidad: 10, admite_decimales: false }],
    })
  })
})
