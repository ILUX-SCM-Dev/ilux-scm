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
})
