import { describe, expect, it } from 'vitest'
import { FILTROS_VACIOS, hayFiltros, ponerFiltros } from './filtrosSolicitudes.js'

describe('filtros de las listas de solicitudes (#170)', () => {
  it('solo manda lo que tiene valor, sin espacios', () => {
    const f = { ...FILTROS_VACIOS, q: '  obra ', cliente: '3' }
    expect(ponerFiltros(new URLSearchParams({ mias: '1' }), f).toString()).toBe('mias=1&q=obra&cliente=3')
    expect(hayFiltros(f)).toBe(true)
    expect(hayFiltros({ ...FILTROS_VACIOS, q: '   ' })).toBe(false)
  })
})
