import { useCallback, useEffect, useState } from 'react'
import { useLocation, useNavigationType, useSearchParams } from 'react-router-dom'

// Los filtros de una lista viven en la dirección: sirven Atrás, recargar y un enlace que abre la lista ya filtrada.
// `vacio`: {filtro: valor por defecto}; lo que está en su valor por defecto no se escribe. Se usa como useState:
// const [f, setF] = useFiltrosUrl(VACIO). `vacio` debe ser siempre el mismo objeto (una constante del módulo).
const leer = (vacio, params) => Object.fromEntries(Object.entries(vacio).map(([k, v]) => [k, params.get(k) ?? v]))

export function useFiltrosUrl(vacio) {
  const [params, setParams] = useSearchParams()
  const { key } = useLocation()
  const llegada = useNavigationType()
  // Copia propia: el router actualiza la dirección un instante después y al escribir rápido se perderían letras
  const [f, setF] = useState(() => leer(vacio, params))

  const cambiar = useCallback(
    (nuevo) => {
      setF(nuevo)
      // Se reemplaza la entrada: Atrás vuelve a la pantalla anterior, no al filtro anterior
      setParams(new URLSearchParams(Object.entries(nuevo).filter(([k, v]) => v !== vacio[k])), { replace: true })
    },
    [setParams, vacio],
  )

  // Atrás o un enlace a esta misma pantalla: mandan los filtros de la dirección. REPLACE es lo que escribe `cambiar`
  useEffect(() => {
    if (llegada === 'REPLACE') return
    const nuevo = leer(vacio, params)
    // Los mismos filtros conservan el mismo objeto: si no, la pantalla pediría sus datos dos veces al abrir
    setF((antes) => (Object.keys(vacio).every((k) => antes[k] === nuevo[k]) ? antes : nuevo))
    // eslint-disable-next-line react-hooks/exhaustive-deps -- solo al cambiar de entrada del historial
  }, [key])

  return [f, cambiar]
}
