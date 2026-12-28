import { expect, it } from 'vitest'
import { readFileSync } from 'fs'

const estilos = readFileSync('src/styles.css', 'utf8') // vitest no entrega el CSS con «?raw»

// AUD-66: .fila-izq reparte el ancho de sus campos con 140 px de base. Una etiqueta va en columna, así que esos
// 140 px se vuelven alto y separan la opción de su texto. Las opciones y casillas usan "check".
it('AUD-94: .fila-izq solo reparte el ancho de sus hijos directos', () => {
  const reglas = [...estilos.matchAll(/^\.fila-izq( >)? input/gm)]
  expect(reglas.map((m) => m[1])).toEqual([' >'])
})

it('ninguna etiqueta usa .fila-izq', () => {
  const fuentes = import.meta.glob('./**/*.jsx', { query: '?raw', import: 'default', eager: true })
  const malas = Object.entries(fuentes).filter(([, texto]) => /<label[^>]*className="[^"]*\bfila-izq\b/.test(texto))
  expect(malas.map(([ruta]) => ruta)).toEqual([])
  expect(Object.keys(fuentes).length).toBeGreaterThan(20) // que de verdad haya leído los archivos
})
