import { describe, expect, it } from 'vitest'
import { coincide, formatearDecimal, formatearEntero, leerDecimal, leerEntero, normalizar } from './formato.js'

describe('enteros', () => {
  it('pone puntos de miles', () => {
    expect(formatearEntero(1234567)).toBe('1.234.567')
    expect(formatearEntero(999)).toBe('999')
    expect(formatearEntero(null)).toBe('')
  })
  it('lee con o sin puntos', () => {
    expect(leerEntero('1.234.567')).toBe(1234567)
    expect(leerEntero('1234')).toBe(1234)
    expect(leerEntero('')).toBeNull()
    expect(leerEntero('12,5')).toBeNaN()
    expect(leerEntero('abc')).toBeNaN()
  })
})

describe('decimales', () => {
  it('muestra coma y no agrega ceros', () => {
    expect(formatearDecimal(1.5)).toBe('1,5')
    expect(formatearDecimal(2)).toBe('2')
    expect(formatearDecimal(1234.25)).toBe('1.234,25')
  })
  it('acepta coma o punto', () => {
    expect(leerDecimal('1,5')).toBe(1.5)
    expect(leerDecimal('1.5')).toBe(1.5)
    expect(leerDecimal('1.234,5')).toBe(1234.5)
    expect(leerDecimal('1.234.567')).toBe(1234567)
  })
  it('rechaza más decimales de los permitidos o texto', () => {
    expect(leerDecimal('1,555')).toBeNaN()
    expect(leerDecimal('1,555', 3)).toBe(1.555)
    expect(leerDecimal('uno')).toBeNaN()
    expect(leerDecimal('')).toBeNull()
  })
})

describe('búsqueda', () => {
  it('ignora tildes y mayúsculas', () => {
    expect(normalizar('  Iluminación VÍA ')).toBe('iluminacion via')
  })
  it('encuentra por partes del nombre en cualquier orden', () => {
    expect(coincide('Tubo EMT 1/2 pulgada', 'tub 1/2')).toBe(true)
    expect(coincide('Tubo EMT 1/2 pulgada', 'pulg emt')).toBe(true)
    expect(coincide('Tubo EMT 1/2 pulgada', 'tubo 3/4')).toBe(false)
  })
})
