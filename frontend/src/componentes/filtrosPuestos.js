// Los filtros que solo llegan por un enlace (las cifras del tablero, D32): no tienen campo en la pantalla, así que se
// dicen en una línea y se pueden quitar. [prefijo de los parámetros `desde` y `hasta`, cómo se lee]
import { fmtDia } from '../util.js'

export const FECHAS_SOLICITUD = [
  ['enviada_', 'Enviadas'],
  ['remisionada_', 'Remisionadas'],
  ['cancelada_', 'Canceladas'],
]
export const FECHAS_REMISION = [['anulada_', 'Anuladas']]

export const vaciosDe = (fechas) =>
  Object.fromEntries(fechas.flatMap(([p]) => [`${p}desde`, `${p}hasta`]).map((k) => [k, '']))

// [{ texto, quitar }]: `quitar` son los filtros en blanco que lo sacan
export function puestos(f, fechas) {
  const lista = []
  if (f.vence) lista.push({ texto: 'Se necesitan en 2 días o ya se pasó la fecha', quitar: { vence: '' } })
  for (const [p, nombre] of fechas) {
    const [desde, hasta] = [f[`${p}desde`], f[`${p}hasta`]]
    if (!desde && !hasta) continue
    const cuando =
      desde && hasta && desde !== hasta
        ? `del ${fmtDia(desde)} al ${fmtDia(hasta)}`
        : desde && hasta
          ? `el ${fmtDia(desde)}`
          : desde
            ? `desde el ${fmtDia(desde)}`
            : `hasta el ${fmtDia(hasta)}`
    lista.push({ texto: `${nombre} ${cuando}`, quitar: { [`${p}desde`]: '', [`${p}hasta`]: '' } })
  }
  return lista
}
