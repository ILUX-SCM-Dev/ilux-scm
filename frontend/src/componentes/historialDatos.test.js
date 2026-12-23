import { describe, expect, it } from 'vitest'
import { esPar, lineasDeCambios, valor } from './historialDatos.js'

// #165: un arreglo de dos valores no siempre es «antes → después»
describe('esPar', () => {
  it('lee como par lo que sí es [antes, después]', () => {
    expect(esPar('MODIFICAR', 'tecnicos', [1, 2])).toBe(true)
    expect(esPar('MODIFICAR', 'observaciones', ['a', 'b'])).toBe(true)
    expect(esPar('CONFIGURAR', 'remision_manual', [true, false])).toBe(true) // AUD-62 (#180)
    expect(esPar('CONFIGURAR', 'siguiente', [5122, 6000])).toBe(true)
    expect(esPar('DESPACHAR', 'estado', ['Generada', 'Despachada'])).toBe(true)
    expect(esPar('DESPACHAR', 'conductor', [null, 'Luis'])).toBe(true)
    expect(esPar('CREAR', 'elementos', [null, ['100 × 5']])).toBe(true) // preparación nueva
    expect(esPar('ELIMINAR', 'elementos', [['100 × 5'], null])).toBe(true) // preparación descartada
  })

  it('no confunde con un par una lista de dos textos', () => {
    expect(esPar('GENERAR', 'elementos', ['100 × 5', '200 × 2'])).toBe(false)
    expect(esPar('RECIBIR', 'novedades', ['100: llegó 4', '200: llegó 1'])).toBe(false)
    expect(esPar('MODIFICAR', 'quedo_pendiente', ['Cable: 3', 'Tubo: 1'])).toBe(false) // cerrar el despacho
    expect(esPar('CREAR', 'actividades', ['Cablear', 'Probar'])).toBe(false)
    expect(esPar('PENDIENTE', 'conductor', 'Luis')).toBe(false)
  })
})

describe('lineasDeCambios', () => {
  it('nombra los campos, muestra las llaves foráneas por su texto y omite lo vacío', () => {
    expect(
      lineasDeCambios('ANULAR', {
        estado: ['Despachada', 'Anulada'],
        numero: '5121',
        proyecto: { id: 3, texto: 'Obra norte' },
        quedo_pendiente: null,
      }),
    ).toEqual([
      { campo: 'estado', nombre: 'Estado', par: true, antes: 'Despachada', despues: 'Anulada' },
      { campo: 'numero', nombre: 'Número', par: false, texto: '5121' },
      { campo: 'proyecto', nombre: 'Proyecto', par: false, texto: 'Obra norte' },
    ])
  })

  it('nombra los campos de la solicitud al crearse y los de un usuario (#166)', () => {
    const nombres = (c) => lineasDeCambios('CREAR', c).map((l) => l.nombre)
    expect(nombres({ tipo_material: true, tipo_cotizacion: false, tipo_equipo_seguridad: true })).toEqual([
      'Material',
      'Cotización',
      'Equipo de seguridad',
    ])
    expect(nombres({ username: 'ana', is_active: true, cedula: '••••0123' })).toEqual(['Usuario', 'Activo', 'Cédula'])
  })

  it('sin cambios no hay líneas', () => {
    expect(lineasDeCambios('MODIFICAR', {})).toEqual([])
    expect(lineasDeCambios('MODIFICAR', null)).toEqual([])
    expect(valor(true)).toBe('Sí')
  })
})
