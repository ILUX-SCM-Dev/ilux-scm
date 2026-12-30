import { afterEach, describe, expect, it } from 'vitest'
import { cantidadConUnidad, conNombreRepetido, nombrador, unidadEnTexto } from './nombres.js'
import { setUnidades } from './util.js'

const lista = [
  { codigo: '100', nombre: 'Cable de ejemplo' },
  { codigo: '200', nombre: 'TUBO  EMT' },
  { codigo: '201', nombre: 'Tubo EMT' },
]

describe('Nombre en vez de código (AUD-112)', () => {
  afterEach(() => setUnidades([]))

  it('dice el nombre; el código solo sale si hay dos con el mismo nombre', () => {
    const nombre = nombrador(lista)
    expect(lista.map(nombre)).toEqual(['Cable de ejemplo', 'TUBO  EMT (código 200)', 'Tubo EMT (código 201)'])
    expect(lista.map(conNombreRepetido(lista))).toEqual([false, true, true])
  })

  it('la cantidad se lee con la unidad en palabras', () => {
    setUnidades([
      { codigo: 'MT', nombre: 'Metro' },
      { codigo: 'UND', nombre: 'Unidad' },
      { codigo: 'GL', nombre: 'Galón' },
      { codigo: 'PR', nombre: 'Par de guantes' },
      { codigo: 'M2', nombre: 'Metro cuadrado' },
      { codigo: 'CJ', nombre: 'Caja (100 m)' },
      { codigo: 'KT', nombre: 'Kit' },
    ])
    expect(cantidadConUnidad('6.00', 'MT')).toBe('6 metros')
    expect(cantidadConUnidad(1, 'UND')).toBe('1 unidad')
    expect(cantidadConUnidad(0, 'UND')).toBe('0 unidades')
    expect(cantidadConUnidad(1250.5, 'MT')).toBe('1.250,5 metros')
    expect(['GL', 'PR', 'M2', 'CJ', 'KT'].map((u) => unidadEnTexto(u, 2))).toEqual([
      'galones',
      'pares de guantes',
      'metros cuadrados',
      'cajas (100 m)',
      'kits',
    ])
    expect(cantidadConUnidad(3, 'ZZ')).toBe('3 ZZ') // sin nombre configurado, la sigla tal cual
  })
})
