import { readFileSync } from 'fs'
import { describe, expect, it } from 'vitest'
import { explicaBotones, opcionesAprobar, quedo, seRecibe, sigueRemision, sigueSolicitud } from './queSigue.js'

// Los estados se leen del servidor: si se agrega uno, esta prueba pide su frase
const estados = (app, desde) => {
  const py = readFileSync(`../backend/${app}/models.py`, 'utf8')
  const clase = py.slice(py.indexOf(desde)).split('TextChoices):')[1]
  return [...clase.split('\n\n')[0].matchAll(/^ +([A-Z_]+) = "/gm)].map((m) => m[1])
}
const ESTADOS_SOLICITUD = estados('solicitudes', 'class Solicitud(')
const ESTADOS_REMISION = estados('remisiones', 'class Remision(')

const s = (estado, extra = {}) => ({ estado, solicitante: 5, solicitante_nombre: 'Oscar', acciones: [], ...extra })

describe('Qué falta y quién lo hace (AUD-114)', () => {
  it('ningún estado se queda sin explicación', () => {
    expect(ESTADOS_SOLICITUD).toHaveLength(9)
    expect(ESTADOS_REMISION).toHaveLength(7)
    for (const e of ESTADOS_SOLICITUD) {
      for (const mira of [{ id: 5 }, { id: 9 }, { id: 8, almacen: true }]) {
        expect(sigueSolicitud(s(e), mira)?.texto, e).toMatch(/\.$/)
      }
    }
    for (const e of ESTADOS_REMISION) {
      expect(seRecibe(e), e).toMatch(/\.$/) // AUD-115
      for (const mira of [{}, { recibe: true }]) expect(sigueRemision({ estado: e }, mira)?.texto, e).toMatch(/\.$/)
    }
  })

  it('aprobada sin firmar: dice que falta la firma y que almacén no la ve', () => {
    const texto = 'Falta la firma de la líder o de la directora. Almacén la verá cuando esté firmada.'
    expect(sigueSolicitud(s('PENDIENTE_AUTORIZACION'), { id: 5 })).toEqual({ toca: false, texto })
    const lider = sigueSolicitud(s('PENDIENTE_AUTORIZACION', { acciones: ['firmar'] }), { id: 9 })
    expect(lider.toca).toBe(true)
    expect(lider.texto).toContain('Puedes firmarla tú.')
  })

  it('con Cotización: falta el cliente y, según el caso, la firma', () => {
    const e = 'PENDIENTE_APROBACION_CLIENTE'
    expect(sigueSolicitud(s(e), {}).texto).toContain('Después falta la firma')
    expect(sigueSolicitud(s(e, { autorizaciones: [{}] }), {}).texto).toContain('después de eso pasa a almacén')
    expect(opcionesAprobar({ tipo_cotizacion: true, espera_aprobacion_cliente: true }).firmar).toContain('cliente')
    // La empresa puede no pedir la aprobación del cliente (D20): manda lo que dice el servidor
    expect(opcionesAprobar({ tipo_cotizacion: true, espera_aprobacion_cliente: false }).firmar).toBe(
      'pasa a almacén de una vez.',
    )
  })

  it('le habla distinto a quien pidió, a almacén y a los demás', () => {
    expect(sigueSolicitud(s('DEVUELTA'), { id: 5 })).toMatchObject({ toca: true })
    expect(sigueSolicitud(s('DEVUELTA'), { id: 9 }).texto).toBe('Falta que Oscar la corrija y la envíe otra vez.')
    expect(sigueSolicitud(s('AUTORIZADA'), { almacen: true }).texto).toContain('Preparar despacho')
    expect(sigueSolicitud(s('AUTORIZADA'), { id: 5 }).texto).toContain('Falta que almacén prepare el despacho')
  })

  it('una remisión generada dice que falta despacharla', () => {
    expect(sigueRemision({ estado: 'GENERADA', acciones: ['despachar'] }).texto).toContain('Falta despacharla')
    expect(sigueRemision({ estado: 'GENERADA' }).texto).toBe(
      'Falta que almacén la despache. Todavía no se puede recibir.',
    )
  })

  it('explica los botones y dice en qué quedó', () => {
    expect(explicaBotones(s('PENDIENTE_AUTORIZACION', { acciones: ['firmar', 'cancelar'] }))).toContain(
      'pasa a almacén',
    )
    expect(quedo('La solicitud 1', 'Autorizada', { texto: 'Sigue X.' })).toBe(
      'La solicitud 1 quedó en «Autorizada». Sigue X.',
    )
  })
})
