// QR de la remisión (#45, #48): `…/r/<uuid>:<firma>`. Sin señal, el celular la reconoce por el uuid entre las
// remisiones que tiene descargadas; la firma la comprueba el servidor al recibir.
export function tokenDe(texto) {
  const t = String(texto || '').trim()
  const m = /\/r\/([^/?#\s]+)/.exec(t)
  return decodeURIComponent(m ? m[1] : t)
}

export const idDeToken = (token) => String(token || '').split(':')[0]
