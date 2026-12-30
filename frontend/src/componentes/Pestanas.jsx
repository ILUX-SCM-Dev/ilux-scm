import { useEffect, useRef, useState } from 'react'

// Pestañas que caben en el celular (AUD-98): si hay más a un lado, ese borde se desvanece con una flecha, y la activa
// siempre queda a la vista. `lista`: [clave, texto]
export default function Pestanas({ lista, activa, onCambio, etiqueta }) {
  const caja = useRef(null)
  const [hay, setHay] = useState({ antes: false, despues: false })

  function medir() {
    const c = caja.current
    if (c) setHay({ antes: c.scrollLeft > 4, despues: c.scrollLeft + c.clientWidth < c.scrollWidth - 4 })
  }
  useEffect(() => {
    medir()
    window.addEventListener('resize', medir)
    return () => window.removeEventListener('resize', medir)
  }, [lista.length])
  useEffect(() => {
    const c = caja.current
    const b = c?.querySelector('[aria-selected="true"]')
    if (b) c.scrollLeft = b.offsetLeft - (c.clientWidth - b.offsetWidth) / 2
    medir()
  }, [activa])

  return (
    <div className={`tabs-caja${hay.antes ? ' hay-antes' : ''}${hay.despues ? ' hay-despues' : ''}`}>
      <div className="tabs" role="tablist" aria-label={etiqueta} ref={caja} onScroll={medir}>
        {lista.map(([k, t]) => (
          <button
            key={k || 'todos'}
            type="button"
            role="tab"
            aria-selected={activa === k}
            className={activa === k ? 'activa' : ''}
            onClick={() => onCambio(k)}
          >
            {t}
          </button>
        ))}
      </div>
    </div>
  )
}
