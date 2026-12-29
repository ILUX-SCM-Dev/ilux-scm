// QR de la remisión (#45, #48): `…/r/<uuid>:<firma>`. Sin señal, el celular la reconoce por el uuid entre las
// remisiones que tiene descargadas; la firma la comprueba el servidor al recibir.
export function tokenDe(texto) {
  const t = String(texto || '').trim()
  const m = /\/r\/([^/?#\s]+)/.exec(t)
  try {
    return decodeURIComponent(m ? m[1] : t)
  } catch {
    return t // un «%» suelto no es un enlace: no debe tumbar la pantalla
  }
}

// Dónde está el código: abajo a la derecha, al final de la remisión (remisiones/documentos.py)
export const DONDE_QR =
  'Busca la hoja que dice «Remisión de materiales», la que trae el conductor. El código QR está al final, abajo a la derecha.'

// AUD-115: ¿lo que se escaneó o se pegó puede ser una remisión? Devuelve '' o qué documento buscar. Solo mira la forma
// (uuid:firma); si es de verdad lo dice el servidor
export function porQueNoEsRemision(texto) {
  const t = String(texto || '').trim()
  if (/^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}:\S+$/i.test(tokenDe(t))) return ''
  if (/\/solicitudes\/|^[A-Z]{2,}-\d{4}-\d+$/i.test(t)) return `Eso es de la solicitud, no de la remisión. ${DONDE_QR}`
  if (/^\d{1,8}$/.test(t)) return `Con el número no se puede abrir: hay que escanear el código QR. ${DONDE_QR}`
  return `Ese código no es de una remisión. ${DONDE_QR}`
}

export const idDeToken = (token) => String(token || '').split(':')[0]
