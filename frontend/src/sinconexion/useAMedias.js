import { useEffect, useState } from 'react'
import { useApp } from '../contexto.jsx'
import { abrirAMedias } from './aMedias.js'

const NADA = { valor: null, guardar: () => {}, borrar: () => {} }

// AUD-129: la copia de lo que se está cambiando en `que`. null mientras se lee; después { valor, guardar, borrar }, con
// `valor` null si no había nada. Al borrarla también se olvida `valor`: no vuelve a ofrecerse en la misma pantalla
export function useAMedias(que) {
  const usuarioId = useApp().user?.id
  const [copia, setCopia] = useState(usuarioId ? null : NADA)
  useEffect(() => {
    if (!usuarioId) return
    let vivo = true
    setCopia(null)
    abrirAMedias(usuarioId, que).then((c) => {
      const mia = {
        ...c,
        borrar: () => {
          mia.valor = null
          return c.borrar()
        },
      }
      if (vivo) setCopia(mia)
    })
    return () => {
      vivo = false
    }
  }, [usuarioId, que])
  return copia
}
