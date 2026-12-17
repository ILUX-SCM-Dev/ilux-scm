import { useEffect, useRef, useState } from 'react'
import SignaturePad from 'signature_pad'

// Recuadro de firma con el dedo o el mouse (remisiones y autorización de solicitudes, #35). Ajusta el lienzo a la
// densidad de la pantalla y conserva el trazo si cambia el tamaño (girar la tablet).
export function usePadFirma() {
  const canvas = useRef(null)
  const pad = useRef(null)
  const [vacia, setVacia] = useState(true)

  useEffect(() => {
    const c = canvas.current
    const ajustar = () => {
      const ratio = Math.max(window.devicePixelRatio || 1, 1)
      const datos = pad.current && !pad.current.isEmpty() ? pad.current.toData() : null
      c.width = c.offsetWidth * ratio
      c.height = c.offsetHeight * ratio
      c.getContext('2d')?.scale(ratio, ratio)
      pad.current?.clear()
      if (datos) pad.current.fromData(datos)
    }
    pad.current = new SignaturePad(c, { penColor: '#000000', minWidth: 1, maxWidth: 2.8 })
    pad.current.addEventListener('endStroke', () => setVacia(pad.current.isEmpty()))
    ajustar()
    window.addEventListener('resize', ajustar)
    return () => {
      window.removeEventListener('resize', ajustar)
      pad.current.off()
    }
  }, [])

  return {
    canvas,
    vacia,
    estaVacia: () => pad.current.isEmpty(),
    limpiar: () => {
      pad.current.clear()
      setVacia(true)
    },
    imagen: () => pad.current.toDataURL('image/png'),
  }
}
