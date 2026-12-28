import { describe, expect, it } from 'vitest'
import { fmtDia, fmtFecha } from './util.js'

describe('fechas en pantalla (AUD-99)', () => {
  it('siempre dd/mm/aaaa, con ceros', () => {
    expect(fmtDia('2027-01-02')).toBe('02/01/2027')
    expect(fmtFecha('2027-01-02T21:36:00Z').replace(/\u00a0/g, ' ')).toBe('02/01/2027, 4:36 p. m.')
    expect([fmtDia(null), fmtFecha('')]).toEqual(['—', '—'])
  })

  it('en hora de Colombia, también al cambiar de día', () => {
    expect(fmtDia('2027-01-02T03:00:00Z')).toBe('01/01/2027')
    expect(fmtFecha('2027-01-02T03:00:00Z')).toMatch(/^01\/01\/2027, 10:00/)
  })

  it('la hora no se parte: solo se puede cortar entre el día y la hora', () => {
    expect(fmtFecha('2027-01-02T21:36:00Z').split(' ')).toHaveLength(2)
  })
})
