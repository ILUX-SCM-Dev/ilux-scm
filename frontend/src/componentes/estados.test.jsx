import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { readFileSync } from 'fs'
import Estado from './Estado.jsx'
import { grupoDe } from './estados.js'

const estilos = readFileSync('src/styles.css', 'utf8') // vitest no entrega el CSS con «?raw»

const color = (nombre) => estilos.match(new RegExp(`--${nombre}: (#[0-9a-f]{6})`))[1]
const luz = (hex) =>
  [1, 3, 5]
    .map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4))
    .reduce((t, c, i) => t + c * [0.2126, 0.7152, 0.0722][i], 0)
const contraste = (a, b) => {
  const [x, y] = [luz(color(a)), luz(color(b))].sort((m, n) => n - m)
  return (x + 0.05) / (y + 0.05)
}

describe('estados (AUD-100)', () => {
  it('cada estado de una solicitud y de una remisión cae en su grupo', () => {
    const grupos = {
      EN_ELABORACION: 'borrador',
      EN_REVISION: 'espera',
      DEVUELTA: 'problema',
      PENDIENTE_APROBACION_CLIENTE: 'espera',
      PENDIENTE_AUTORIZACION: 'espera',
      AUTORIZADA: 'marcha',
      EN_PROCESO_DESPACHO: 'marcha',
      REMISIONADA: 'listo',
      CANCELADA: 'anulado',
      EN_PREPARACION: 'marcha',
      GENERADA: 'marcha',
      DESPACHADA: 'marcha',
      PENDIENTE_ENTREGA: 'problema',
      RECIBIDA: 'listo',
      RECIBIDA_NOVEDADES: 'problema',
      ANULADA: 'anulado',
    }
    for (const [estado, grupo] of Object.entries(grupos)) expect([estado, grupoDe(estado)]).toEqual([estado, grupo])
  })

  it('lleva el nombre escrito y un ícono, no solo el color', () => {
    render(<Estado estado="DEVUELTA" nombre="Devuelta para corrección" />)
    const e = screen.getByText('Devuelta para corrección')
    expect(e).toHaveClass('estado-problema')
    expect(e.querySelector('svg')).toBeTruthy()
  })

  it('el texto se lee sobre su fondo (contraste AA, 4,5)', () => {
    const pares = [
      ['neutro-texto', 'neutro-fondo'],
      ['aviso', 'aviso-fondo'],
      ['marcha-texto', 'marcha-fondo'],
      ['ok-texto', 'ok-fondo'],
      ['mal-texto', 'mal-fondo'],
    ]
    for (const [texto, fondo] of pares) expect(contraste(texto, fondo), texto).toBeGreaterThan(4.5)
  })
})
