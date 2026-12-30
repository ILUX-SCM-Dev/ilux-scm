import { useEffect, useRef } from 'react'
import { api } from '../api.js'

// AUD-139: las listas largas se piden de a 50. Después de «Cargar más», un aviso en vivo volvía a pedir solo la primera
// página: la lista se encogía y la pantalla saltaba. Al refrescar se vuelven a pedir todas las que estaban a la vista.
const sinRepetir = (antes, r) => {
  const ya = new Set(antes.map((x) => x.id)) // algo pudo cambiar de página entre una petición y la otra
  return { ...r, results: [...antes, ...r.results.filter((x) => !ya.has(x.id))] }
}

export const paginaSiguiente = (url) => api.get(url.replace(/^.*\/api/, ''))

export async function pedirHasta(ruta, cuantas) {
  let datos = await api.get(ruta)
  while (datos.next && datos.results.length < cuantas()) {
    const mas = sinRepetir(datos.results, await paginaSiguiente(datos.next))
    if (mas.results.length === datos.results.length) break
    datos = mas
  }
  return datos
}

// `refrescar(ruta)`: lo que está a la vista. `pideMas()`: se tocó «Cargar más», así que un aviso que llegue antes de la
// respuesta también trae esa página
export function useALaVista(filas) {
  const cuantas = useRef(0)
  useEffect(() => {
    cuantas.current = filas?.length ?? 0
  }, [filas])
  const fijo = useRef(null)
  fijo.current ??= {
    refrescar: (ruta) => pedirHasta(ruta, () => cuantas.current),
    pideMas: () => (cuantas.current += 1),
    sumar: (datos, r) => sinRepetir(datos.results, r),
  }
  return fijo.current
}
