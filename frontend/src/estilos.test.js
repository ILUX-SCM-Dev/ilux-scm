import { describe, expect, it } from 'vitest'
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

// AUD-113: el panel de la campana (20) quedaba debajo del menú (30) porque los números estaban sueltos
it('AUD-113: las capas salen de variables y van en orden', () => {
  const sueltos = [...estilos.matchAll(/z-index:\s*([^;]+);/g)].map((m) => m[1]).filter((v) => !/^var\(--capa-/.test(v))
  expect(sueltos).toEqual([])
  const capas = Object.fromEntries([...estilos.matchAll(/--capa-([a-z]+): (\d+);/g)].map((m) => [m[1], Number(m[2])]))
  const orden = ['dentro', 'barra', 'lista', 'menu', 'avisos', 'dialogo', 'mensaje', 'saltar']
  expect(Object.keys(capas).sort((a, b) => capas[a] - capas[b])).toEqual(orden)
  const de = (selector) => new RegExp(`^\\${selector} \\{[^}]*z-index: var\\(--capa-([a-z]+)\\)`, 'm').exec(estilos)[1]
  expect([de('.nav'), de('.campana-panel'), de('.modal-fondo')]).toEqual(['menu', 'avisos', 'dialogo'])
})

describe('AUD-141: en el celular nada queda tapado ni diminuto', () => {
  const celular = [...estilos.matchAll(/@media \(max-width: 719px\) \{\n([\s\S]*?)\n\}/g)].map((m) => m[1]).join('\n')

  it('la barra de «Nueva solicitud» se pega encima del menú, en un renglón', () => {
    const barra = /^ {2}\.barra-acciones \{([^}]*)\}/m.exec(celular)[1]
    expect(barra).toContain('bottom: calc(var(--alto-nav) + env(safe-area-inset-bottom))')
    expect(barra).toContain('grid-template-columns: 1fr 1fr auto')
    expect(celular).toMatch(/html:has\(\.barra-acciones\) \{\s*scroll-padding-bottom: calc\(var\(--alto-nav\)/)
  })

  it('el estado en las listas mide 14 px o más', () => {
    const tamanos = [...estilos.matchAll(/^\s*(?:\.tabla )?\.estado \{([^}]*)\}/gm)]
      .map((m) => /font-size: ([\d.]+)rem/.exec(m[1])?.[1])
      .filter(Boolean)
    expect(tamanos.length).toBeGreaterThan(0)
    expect(tamanos.every((t) => Number(t) >= 0.875)).toBe(true)
  })

  it('las actividades salen numeradas aunque su renglón sea flex', () => {
    expect(estilos).toMatch(/\.actividades > li::before \{[^}]*content: counter\(actividad\)/)
  })
})
