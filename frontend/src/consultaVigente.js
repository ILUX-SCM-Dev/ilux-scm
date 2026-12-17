import { useEffect, useMemo, useRef } from 'react'

// AUD-18: solo vale la respuesta de la última consulta. Cada consulta pide un turno; al llegar la respuesta se
// pregunta si ese turno sigue siendo el último (cambió el filtro, se escribió otra búsqueda, se salió de la
// pantalla). Sirve igual para "Ver más": si mientras tanto cambió el filtro, esa página se descarta.
export function useConsultaVigente() {
  const turno = useRef(0)
  useEffect(
    () => () => {
      turno.current += 1 // al desmontar, nada de lo pendiente se aplica
    },
    [],
  )
  // Un solo objeto para toda la vida del componente: si cambiara en cada render, las consultas que dependen de él
  // se repetirían en cada render
  return useMemo(
    () => ({
      nueva: () => (turno.current += 1),
      actual: () => turno.current,
      vigente: (t) => t === turno.current,
    }),
    [],
  )
}
