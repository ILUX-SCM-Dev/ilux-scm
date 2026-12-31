import { useRef } from 'react'

// AUD-15 / AUD-35: lo que la persona vio al abrir un diálogo o empezar una acción. Se confirma con ESA versión (el
// servidor rechaza con 409 si ya no es la vigente) y, si mientras tanto llega una más nueva en vivo, `cambio` avisa
// para no confirmar sobre algo distinto de lo revisado. Nunca adopta sola la versión nueva.
// `inicial`: lo que se había visto antes de salir, si se retoma algo a medias (AUD-129).
export function useBase(actual, inicial = actual) {
  const base = useRef(inicial)
  const cambio = actual?.id === base.current?.id && actual?.version !== base.current?.version
  return { base: base.current, cambio }
}
