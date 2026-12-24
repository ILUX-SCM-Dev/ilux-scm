import { useEffect, useRef } from 'react'
import { agrupar } from './agrupar.js'

// La pantalla vuelve a pedir sus datos cuando llega un aviso que le importa (#66) o al reconectar el canal.
// `tipos`: lista de tipos exactos o prefijos terminados en "." (por ejemplo 'solicitud.').
// Las listas pasan `cada` (ms): si llegan varios avisos seguidos, se piden una vez y no una por aviso (AUD-73).
export const CADA_LISTA = 2000

export function useAviso(tipos, alLlegar, cada = 0) {
  const fn = useRef(alLlegar)
  fn.current = alLlegar
  const clave = tipos.join('|')
  useEffect(() => {
    const lista = clave.split('|')
    const pedir = cada ? agrupar(() => fn.current(), cada) : null
    const f = (e) => {
      const t = e.detail?.tipo || ''
      if (t === 'reconexion' || lista.some((x) => (x.endsWith('.') ? t.startsWith(x) : t === x)))
        (pedir || fn.current)(e.detail)
    }
    window.addEventListener('ilux:aviso', f)
    return () => {
      window.removeEventListener('ilux:aviso', f)
      pedir?.cancelar()
    }
  }, [clave, cada])
}
