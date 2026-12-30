// Formato de números y textos para los campos (#24). Colombia: miles con punto y decimales con coma.
// El valor que se guarda y viaja a la API nunca lleva formato: número o null (y texto "AAAA-MM-DD" en fechas).

const LOCAL = 'es-CO'

// "1 elemento", "1.234 elementos"
export const plural = (n, uno, varios) => `${formatearEntero(n)} ${n === 1 ? uno : varios}`

// "1.234.567" (sin decimales). null o vacío -> ''.
export function formatearEntero(n) {
  if (n === null || n === undefined || n === '' || Number.isNaN(n)) return ''
  return new Intl.NumberFormat(LOCAL, { maximumFractionDigits: 0, useGrouping: true }).format(n)
}

// La cotización interna es texto porque hay unas con letras: «1200» se ve «1.200»; «COT-045» y «0045» quedan igual
export const conMiles = (texto) => (/^[1-9]\d*$/.test(texto ?? '') ? formatearEntero(Number(texto)) : texto)

// Lo que escribió la persona -> entero o null. Acepta "1.234", "1234" y "1 234". Devuelve NaN si no es entero: un
// punto que no separa miles es un decimal, "1.5" no es 15 (AUD-120).
export function leerEntero(texto) {
  const t = String(texto ?? '').replace(/\s/g, '')
  if (t === '') return null
  if (!/^-?(\d+|[1-9]\d{0,2}(\.\d{3})+)$/.test(t)) return NaN
  return Number(t.replace(/\./g, ''))
}

// ¿El cambio de `antes` a `ahora` solo borró, o solo agregó cifras? Entonces los puntos son los de miles que puso el
// campo ("1.234" -> "1.23" es 123). Si la persona escribió un punto o reemplazó un pedazo, no se adivina.
export function puntosDelCampo(antes, ahora) {
  if (antes !== formatearEntero(leerEntero(antes))) return false
  const [corto, largo] = antes.length < ahora.length ? [antes, ahora] : [ahora, antes]
  let i = 0
  while (i < corto.length && corto[i] === largo[i]) i++
  const resto = corto.length - i
  if (resto && corto.slice(i) !== largo.slice(-resto)) return false
  return largo === antes || /^\d*$/.test(largo.slice(i, largo.length - resto))
}

// "1,5" (hasta `decimales`). No agrega ceros: 2 -> "2", 2.5 -> "2,5".
export function formatearDecimal(n, decimales = 2) {
  if (n === null || n === undefined || n === '' || Number.isNaN(n)) return ''
  return new Intl.NumberFormat(LOCAL, { maximumFractionDigits: decimales, useGrouping: true }).format(n)
}

// "1,5", "1.5" o "1.234,5" -> número o null. NaN si no es válido o tiene más de `decimales` decimales.
export function leerDecimal(texto, decimales = 2) {
  let t = String(texto ?? '').replace(/\s/g, '')
  if (t === '') return null
  if (t.includes(',')) {
    // Con coma, la coma es el decimal y los puntos son miles
    t = t.replace(/\./g, '').replace(',', '.')
  } else if ((t.match(/\./g) || []).length > 1) {
    // Varios puntos sin coma: son separadores de miles ("1.234.567")
    t = t.replace(/\./g, '')
  }
  const re = new RegExp(`^-?\\d+(\\.\\d{1,${decimales}})?$`)
  if (!re.test(t)) return NaN
  return Number(t)
}

// Para buscar sin importar mayúsculas ni tildes: "Ñandú Válvula" -> "nandu valvula"
export function normalizar(texto) {
  return String(texto ?? '')
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .toLowerCase()
    .trim()
}

// ¿Todas las palabras de la búsqueda aparecen en el texto? "tub 1/2" encuentra "Tubo EMT 1/2 pulgada"
export function coincide(texto, busqueda) {
  const t = normalizar(texto)
  return normalizar(busqueda)
    .split(/\s+/)
    .filter(Boolean)
    .every((p) => t.includes(p))
}

// Fecha de hoy en Colombia como "AAAA-MM-DD" (para el `min` de una fecha requerida)
export function hoy() {
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Bogota' }).format(new Date())
}
