import { describe, expect, it } from 'vitest'

// AUD-78: los códigos de docs/decisiones.md son para el equipo; en la pantalla no dicen nada
const fuentes = import.meta.glob('./**/*.jsx', { query: '?raw', import: 'default', eager: true })

describe('textos de la interfaz', () => {
  it('no muestran códigos internos como «(D29)»', () => {
    const malos = []
    for (const [archivo, texto] of Object.entries(fuentes)) {
      if (/\.test\.jsx$|Componentes\.jsx$/.test(archivo)) continue // la guía de componentes solo sale en desarrollo
      const sinComentarios = texto.replace(/\/\*[\s\S]*?\*\//g, '').replace(/\/\/ .*$/gm, '')
      for (const m of sinComentarios.matchAll(/.{0,30}\((?:D|P|Q|RN|AUD-|#)\d+\)/g)) malos.push(`${archivo}: ${m[0]}`)
    }
    expect(malos).toEqual([])
  })

  const pantallas = Object.entries(fuentes).filter(([a]) => !/\.test\.jsx$|(Panel|Herramientas)\.jsx$/.test(a))

  // AUD-102: la hora termina en «p. m.»; un punto después sale doble
  it('no ponen un punto después de una fecha con hora', () => {
    const malos = pantallas.filter(([, texto]) => /fmtFecha\([^)]*\)\}(\{[^{}]*\})?\./.test(texto))
    expect(malos.map(([a]) => a)).toEqual([])
  })

  // AUD-103: Panel y Herramientas son del prototipo y la app no los muestra
  it('no prometen lo que la V1 no tiene', () => {
    const malos = pantallas.filter(([, texto]) => /próximas versiones|hasta su devolución|próximamente/i.test(texto))
    expect(malos.map(([a]) => a)).toEqual([])
  })
})
