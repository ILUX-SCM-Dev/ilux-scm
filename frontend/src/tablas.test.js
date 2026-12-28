import { expect, it } from 'vitest'

const fuentes = import.meta.glob(['./**/*.jsx', '!./**/*.test.jsx'], { query: '?raw', import: 'default', eager: true })

// Una tabla suelta se corta o corre la página entera en el celular (AUD-85, AUD-104): todas usan componentes/Tabla.jsx
it('toda lista usa el componente Tabla', () => {
  const conTabla = Object.keys(fuentes).filter((f) => fuentes[f].includes('<table'))
  expect(conTabla).toEqual(['./componentes/Tabla.jsx'])
  expect(Object.values(fuentes).filter((t) => t.includes('<Tabla')).length).toBeGreaterThan(9)
})
