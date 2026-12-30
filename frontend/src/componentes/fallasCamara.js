// Por qué no abrió la cámara, en palabras de la persona (AUD-140). El lector rechaza con un texto («Error getting
// userMedia, error = NotAllowedError: …») o con el error del navegador: lo que dice qué pasó es el nombre.
const FALLAS = [
  [/NotAllowed|PermissionDenied|SecurityError/, 'permiso'],
  [/NotFound|DevicesNotFound|Overconstrained/, 'sin-camara'],
  [/NotReadable|TrackStart|AbortError/, 'ocupada'],
  [/not supported/i, 'https'], // el navegador no deja usarla en una dirección sin https
]

export function fallaDe(e) {
  const texto = `${e?.name || ''} ${e?.message || e || ''}`
  return FALLAS.find(([patron]) => patron.test(texto))?.[1] || 'otra'
}

export const MENSAJES = {
  permiso: ['La app no tiene permiso para usar la cámara', 'Dale el permiso así y toca «Intentar otra vez»:'],
  'sin-camara': ['No encontramos una cámara', 'Este equipo no tiene cámara o está desconectada.'],
  ocupada: [
    'Otra app está usando la cámara',
    'Cierra las demás apps que usan la cámara, como WhatsApp o una videollamada, y toca «Intentar otra vez».',
  ],
  https: [
    'La cámara no se puede usar en esta dirección',
    'La dirección de la app tiene que empezar por https://. Avísale al administrador.',
  ],
  otra: ['No se pudo abrir la cámara', 'Toca «Intentar otra vez». Si sigue igual, cierra la app y vuelve a abrirla.'],
}

const ANDROID = [
  'En Android',
  ['Arriba, toca el dibujo que está a la izquierda de la dirección.', 'Toca «Permisos» y activa «Cámara».'],
  'Si abres la app desde un ícono del celular: deja el dedo sobre el ícono, toca «Información» y luego «Permisos».',
]
const IPHONE = [
  'En iPhone',
  ['Abre «Ajustes» y busca «Safari».', 'Toca «Cámara» y elige «Permitir».', 'Vuelve a esta pantalla.'],
]

// Los pasos del celular que tiene en la mano; si no se sabe cuál es, los dos
export function pasosPermiso(agente = navigator.userAgent) {
  if (/iPhone|iPad|iPod/.test(agente)) return [IPHONE]
  if (/Android/.test(agente)) return [ANDROID]
  return [ANDROID, IPHONE]
}
