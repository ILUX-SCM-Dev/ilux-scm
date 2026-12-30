// AUD-120: un número mal escrito («1,5» técnicos) queda en su campo, en rojo y sin valor. Antes de guardar se revisa que
// no haya ninguno: si no, se guardaría vacío sin avisar. Lleva el cursor al primero y devuelve el mensaje, o ''.
export function numeroPorCorregir(contenedor) {
  const campo = contenedor?.querySelector('.campo-numero[aria-invalid="true"]')
  if (!campo) return ''
  // En el centro: abajo lo tapa la barra de botones del celular
  campo.focus({ preventScroll: true })
  campo.scrollIntoView?.({ block: 'center' })
  const etiqueta = campo.labels?.[0]?.firstChild?.textContent.trim()
  return `Corrige el número que está en rojo${etiqueta ? `: ${etiqueta}` : ''}.`
}
