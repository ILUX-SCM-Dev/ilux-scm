// Cómo se le nombra un elemento a una persona (AUD-112): por su nombre, no por su código. Quien recibe en la obra no
// conoce los códigos. El código solo se agrega cuando en la misma lista hay dos elementos con el mismo nombre.
import { formatearDecimal } from './formato.js'
import { etiquetaUnidad } from './util.js'

const igualar = (t) =>
  String(t ?? '')
    .replace(/\s+/g, ' ')
    .trim()
    .toLowerCase()

// Devuelve ¿este elemento comparte el nombre con otro de la lista?
export function conNombreRepetido(lista) {
  const veces = new Map()
  for (const e of lista) veces.set(igualar(e.nombre), (veces.get(igualar(e.nombre)) || 0) + 1)
  return (e) => veces.get(igualar(e.nombre)) > 1
}

// Para una frase: "Tubo EMT de 3/4" o, si hay otro igual, "Tubo EMT de 3/4 (código 200)"
export function nombrador(lista) {
  const repetido = conNombreRepetido(lista)
  return (e) => (repetido(e) ? `${e.nombre} (código ${e.codigo})` : e.nombre)
}

function pluralizar(palabra) {
  if (/[sx]$/.test(palabra)) return palabra
  if (/[aeiouáéó]$/.test(palabra)) return `${palabra}s`
  if (/z$/.test(palabra)) return palabra.replace(/z$/, 'ces')
  if (/[áéíóú]n$/.test(palabra)) return palabra.replace(/([áéíóú])n$/, (_, v) => `${'aeiou'['áéíóú'.indexOf(v)]}nes`)
  return /[dlnrjy]$/.test(palabra) ? `${palabra}es` : `${palabra}s`
}

// "Metro" -> "metros", "Unidad" -> "unidades", "Par de guantes" -> "pares de guantes". Los nombres de las unidades los
// escribe el administrador. Una sigla (MT) se deja como está.
export function unidadEnTexto(unidad, n) {
  const nombre = etiquetaUnidad(unidad)
  if (!nombre || nombre === nombre.toUpperCase()) return nombre || ''
  const palabras = nombre.toLowerCase().split(' ')
  if (Number(n) === 1) return palabras.join(' ')
  const corte = palabras.findIndex((p) => ['de', 'del', 'por', 'x', 'con'].includes(p) || !/^\p{L}+$/u.test(p))
  return palabras.map((p, i) => (corte >= 0 && i >= corte ? p : pluralizar(p))).join(' ')
}

// "6 metros", "1 unidad"
export const cantidadConUnidad = (n, unidad) => `${formatearDecimal(Number(n))} ${unidadEnTexto(unidad, n)}`.trim()
