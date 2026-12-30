import { useEffect, useRef, useState } from 'react'

// Editar en la misma lista (AUD-123): el formulario se abre debajo de la fila que se tocó, de a uno a la vez, y al
// terminar la persona queda en esa misma fila. Lo escrito vive aquí y no en la fila: si la fila sale de la lista (por la
// búsqueda o porque alguien la cambió), no se pierde. Se usa con FormEdicion.
export function useEdicion() {
  const raiz = useRef(null) // el contenedor de la pantalla: ahí se busca a dónde llevar el cursor
  const [abierta, setAbierta] = useState(null) // { tipo, id, fila, nombre, original, datos, version }
  const [error, setError] = useState('')
  const [guardando, setGuardando] = useState(false)
  const [entrada, setEntrada] = useState(0) // cambia al abrir: lleva el cursor al primer campo
  const [salida, setSalida] = useState(null) // al cerrar: { clave, region }

  // Solo al abrir. Si el formulario cambia de lugar mientras se busca, no se le quita el cursor a la persona
  useEffect(() => {
    if (!entrada) return
    const form = raiz.current?.querySelector('.fila-edicion form')
    form?.querySelector('input, select')?.focus({ preventScroll: true })
    // Lo justo para verlo completo; si no cabe en la pantalla, desde el título
    form?.scrollIntoView?.({ block: form.offsetHeight > window.innerHeight * 0.7 ? 'start' : 'nearest' })
  }, [entrada])

  // Si una lista de más arriba crece mientras se edita (terminó de cargar o llegó un aviso), empuja el formulario. Se
  // vuelve a mostrar solo si lo movió la página: si fue la persona la que se corrió, no se toca
  const lugar = useRef(null)
  useEffect(() => {
    const form = abierta && raiz.current?.querySelector('.fila-edicion form')
    if (!form) return void (lugar.current = null)
    const r = form.getBoundingClientRect()
    const ahora = r.top + window.scrollY
    const empujado = lugar.current !== null && lugar.current !== ahora
    lugar.current = ahora
    if (empujado && form.contains(document.activeElement) && (r.bottom < 0 || r.top > window.innerHeight))
      form.scrollIntoView?.({ block: 'nearest' })
  })

  useEffect(() => {
    if (!salida) return
    // Si la fila ya no está (por ejemplo, el nombre nuevo no coincide con la búsqueda), queda en su lista
    const destino = raiz.current?.querySelector(`[data-editar="${salida.clave}"]`) || salida.region
    destino?.focus({ preventScroll: true })
    destino?.scrollIntoView?.({ block: 'nearest' })
  }, [salida])

  const es = (tipo, id) => abierta?.tipo === tipo && abierta.id === id
  const hayCambios = () => JSON.stringify(abierta.datos) !== JSON.stringify(abierta.original)

  // `x`: la fila. `datos`: solo lo que se edita
  function abrir(tipo, x, nombre, datos) {
    if (guardando) return
    if (!es(tipo, x.id)) {
      if (
        abierta &&
        hayCambios() &&
        !window.confirm(`No has guardado los cambios de «${abierta.nombre}». ¿Descartarlos y editar «${nombre}»?`)
      )
        return
      setAbierta({ tipo, id: x.id, fila: x, nombre, original: datos, datos, version: x.version })
      setError('')
    }
    setEntrada((n) => n + 1)
  }

  function cambiar(parcial) {
    setAbierta((a) => ({ ...a, datos: { ...a.datos, ...parcial } }))
    setError('')
  }

  function cerrar() {
    const region = raiz.current?.querySelector('.fila-edicion')?.closest('[role="region"]')
    setSalida({ clave: `${abierta.tipo}-${abierta.id}`, region })
    setAbierta(null)
    setError('')
  }

  // Si `enviar` falla, el formulario sigue abierto con lo escrito y dice por qué
  async function guardar(enviar) {
    if (guardando) return
    setGuardando(true)
    setError('')
    try {
      await enviar(abierta)
      cerrar()
    } catch (e) {
      setError(e.message)
    } finally {
      setGuardando(false)
    }
  }

  // La versión que se acaba de ver: el próximo «Guardar» ya no choca con ella
  const ponerVersion = (version) => setAbierta((a) => ({ ...a, version }))

  // Las props del botón «Editar» de una fila
  const boton = (tipo, id) => ({ 'data-editar': `${tipo}-${id}`, 'aria-expanded': es(tipo, id) })

  // Las filas con el formulario debajo de la suya. Si ya no está en la lista, el formulario va de primero (`fuera`).
  // El formulario lleva siempre la misma `key`: al moverse conserva el cursor y lo escrito
  function conFormulario(tipo, lista, fila, formulario) {
    const filas = lista.flatMap((x) => (es(tipo, x.id) ? [fila(x), formulario(false)] : [fila(x)]))
    const fuera = abierta?.tipo === tipo && !lista.some((x) => x.id === abierta.id)
    return fuera ? [formulario(true), ...filas] : filas
  }

  return { raiz, abierta, error, guardando, es, abrir, cambiar, cerrar, guardar, ponerVersion, boton, conFormulario }
}
