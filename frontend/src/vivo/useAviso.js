import { useEffect, useRef } from 'react'

// La pantalla vuelve a pedir sus datos cuando llega un aviso que le importa (#66) o al reconectar el canal.
// `tipos`: lista de tipos exactos o prefijos terminados en "." (por ejemplo 'solicitud.').
export function useAviso(tipos, alLlegar) {
  const fn = useRef(alLlegar)
  fn.current = alLlegar
  const clave = tipos.join('|')
  useEffect(() => {
    const lista = clave.split('|')
    const f = (e) => {
      const t = e.detail?.tipo || ''
      if (t === 'reconexion' || lista.some((x) => (x.endsWith('.') ? t.startsWith(x) : t === x))) fn.current(e.detail)
    }
    window.addEventListener('ilux:aviso', f)
    return () => window.removeEventListener('ilux:aviso', f)
  }, [clave])
}
