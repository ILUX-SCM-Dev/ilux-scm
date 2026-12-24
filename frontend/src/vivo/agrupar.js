// Varios avisos seguidos producen una recarga ya mismo y, si llegaron más mientras tanto, UNA más al final (AUD-73).
// Nunca se pierde el último: lo que llega durante una recarga puede ser un cambio que esa recarga no alcanzó a leer.
export function agrupar(recargar, espera) {
  let ocupado = false
  let otra = false
  let cancelado = false
  let reloj
  async function correr() {
    ocupado = true
    otra = false
    try {
      await recargar()
    } catch {
      /* cada recarga avisa sus propios errores */
    }
    if (cancelado) return
    reloj = setTimeout(() => {
      ocupado = false
      if (otra) correr()
    }, espera)
  }
  const pedir = () => {
    if (cancelado) return
    if (ocupado) otra = true
    else correr()
  }
  pedir.cancelar = () => {
    cancelado = true
    clearTimeout(reloj)
  }
  return pedir
}
