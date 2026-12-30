export const ZONA = 'America/Bogota'
// Un solo formato en pantalla (AUD-99): 02/01/2027 y 02/01/2027, 4:36 p. m. La hora nunca se parte en dos líneas
const DIA = new Intl.DateTimeFormat('es-CO', { timeZone: ZONA, day: '2-digit', month: '2-digit', year: 'numeric' })
const HORA = new Intl.DateTimeFormat('es-CO', { timeZone: ZONA, hour: 'numeric', minute: '2-digit', hour12: true })
// Un día suelto (2027-01-02) no tiene hora: ya es el día de Colombia y no se convierte
export const fmtDia = (iso) => {
  if (!iso) return '—'
  return iso.length === 10 ? iso.split('-').reverse().join('/') : DIA.format(new Date(iso))
}
export const fmtFecha = (iso) => {
  if (!iso) return '—'
  const f = new Date(iso)
  return `${DIA.format(f)}, ${HORA.format(f).replace(/\s/g, '\u00a0')}`
}

// "12,5" o "12.5" -> número. Devuelve NaN si no es válido.
export function aNumero(texto) {
  const t = String(texto ?? '')
    .trim()
    .replace(',', '.')
  if (!/^\d+(\.\d{1,2})?$/.test(t)) return NaN
  return Number(t)
}

export function errorCantidad(texto, admiteDecimales) {
  const n = aNumero(texto)
  if (Number.isNaN(n)) return 'Cantidad no válida (máx. 2 decimales).'
  if (n <= 0) return 'Debe ser mayor que cero.'
  if (!admiteDecimales && !Number.isInteger(n)) return 'Solo se permiten enteros en esta unidad.'
  return ''
}

// Nombres de las unidades: vienen de la configuración (#63); el contexto los carga con setUnidades
let NOMBRES_UNIDAD = {}
export const setUnidades = (lista) => {
  NOMBRES_UNIDAD = Object.fromEntries((lista || []).map((u) => [u.codigo, u.nombre]))
}
export const etiquetaUnidad = (u) => NOMBRES_UNIDAD[u] || u
export const TIPOS = { MATERIAL: 'Material', HERRAMIENTA: 'Herramienta', EQUIPO: 'Equipo' }

export function uuid() {
  if (crypto.randomUUID) return crypto.randomUUID()
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0
    return (c === 'x' ? r : (r & 0x3) | 0x8).toString(16)
  })
}

export function leer(clave, defecto) {
  try {
    const v = localStorage.getItem(clave)
    return v ? JSON.parse(v) : defecto
  } catch {
    return defecto
  }
}
export function guardar(clave, valor) {
  try {
    valor === undefined || valor === null
      ? localStorage.removeItem(clave)
      : localStorage.setItem(clave, JSON.stringify(valor))
  } catch {
    /* lleno o bloqueado */
  }
}

export function pitido() {
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)()
    const o = ctx.createOscillator()
    const g = ctx.createGain()
    o.type = 'square'
    o.frequency.value = 1100
    g.gain.value = 0.06
    o.connect(g)
    g.connect(ctx.destination)
    o.start()
    o.stop(ctx.currentTime + 0.09)
    setTimeout(() => ctx.close(), 300)
  } catch {
    /* sin audio */
  }
  try {
    navigator.vibrate?.(50)
  } catch {
    /* sin vibración */
  }
}
