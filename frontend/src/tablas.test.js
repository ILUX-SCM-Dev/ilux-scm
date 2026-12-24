import { expect, it } from 'vitest'

const fuentes = import.meta.glob(['./**/*.jsx', '!./**/*.test.jsx'], { query: '?raw', import: 'default', eager: true })

// Una tabla mide 480 px como mínimo (styles.css). Sin su contenedor, en un celular se corre la página entera (AUD-85)
it('AUD-85: toda tabla va dentro de un contenedor que se desliza', () => {
  const sueltas = []
  let tablas = 0
  for (const [archivo, texto] of Object.entries(fuentes)) {
    const lineas = texto.split('\n')
    lineas.forEach((linea, i) => {
      if (!linea.includes('<table')) return
      tablas += 1
      if (!lineas[i - 1].includes('tabla-scroll')) sueltas.push(`${archivo}:${i + 1}`)
    })
  }
  expect(tablas).toBeGreaterThan(10)
  expect(sueltas).toEqual([])
})
