import { useEffect, useId, useRef, useState } from 'react'
import { coincide } from '../../formato.js'
import Icono from '../Icono.jsx'

// Base de ListaBusqueda y TextoSugerencias (#24). Patrón "combobox" de WAI-ARIA 1.2: el foco se queda en el
// campo de texto y las flechas mueven la opción activa (aria-activedescendant), así funciona igual con teclado,
// lector de pantalla y dedo.
//
// modo "lista": solo se puede elegir una opción (proyecto, cliente: D21). Al salir sin elegir, vuelve a la elegida.
// modo "libre": el texto es el valor y las opciones solo son sugerencias (conductor: D15).
//
// opciones: [{ valor, etiqueta, detalle? }]. Se filtran en el navegador, así sirven también sobre la copia
// guardada en el celular sin señal (D11). Con `buscar(texto) -> Promise<opciones>` se piden al servidor; si falla
// (sin señal), se usan las `opciones` locales.
export default function Combo({
  modo,
  a11y,
  texto,
  setTexto,
  opciones = [],
  buscar,
  minLetras = 2,
  maxResultados = 50,
  alElegir,
  alSalir,
  alLimpiar,
  placeholder,
  deshabilitado,
}) {
  const base = useId()
  const idLista = `${base}-lista`
  const [abierta, setAbierta] = useState(false)
  const [activa, setActiva] = useState(-1)
  const [remotas, setRemotas] = useState(null)
  const [cargando, setCargando] = useState(false)
  const [sinSenal, setSinSenal] = useState(false)
  const ultima = useRef(0)
  // La función de búsqueda puede cambiar en cada render del padre: se guarda aparte para no repetir la búsqueda
  const buscarRef = useRef(buscar)
  useEffect(() => {
    buscarRef.current = buscar
  })
  const hayBusqueda = Boolean(buscar)

  const suficiente = texto.trim().length >= minLetras
  const fuente =
    hayBusqueda && remotas && !sinSenal
      ? remotas
      : opciones.filter((o) => coincide(`${o.etiqueta} ${o.detalle || ''}`, texto)) // también por el detalle (número, cliente)
  const resultados = suficiente ? fuente.slice(0, maxResultados) : []
  const mostrar = abierta && suficiente

  useEffect(() => {
    if (!hayBusqueda || !abierta || !suficiente) return
    const n = ++ultima.current
    const t = setTimeout(async () => {
      setCargando(true)
      try {
        const r = await buscarRef.current(texto.trim())
        if (n === ultima.current) {
          setRemotas(r)
          setSinSenal(false)
        }
      } catch {
        if (n === ultima.current) setSinSenal(true)
      } finally {
        if (n === ultima.current) setCargando(false)
      }
    }, 250)
    return () => clearTimeout(t)
  }, [hayBusqueda, texto, abierta, suficiente])

  function elegir(op) {
    alElegir(op)
    setAbierta(false)
    setActiva(-1)
  }

  function alTeclear(e) {
    if (e.key === 'ArrowDown') {
      e.preventDefault()
      if (!abierta) setAbierta(true)
      setActiva((i) => Math.min(i + 1, resultados.length - 1))
    } else if (e.key === 'ArrowUp') {
      e.preventDefault()
      setActiva((i) => Math.max(i - 1, 0))
    } else if (e.key === 'Enter' && mostrar && activa >= 0 && resultados[activa]) {
      e.preventDefault()
      elegir(resultados[activa])
    } else if (e.key === 'Escape' && abierta) {
      e.preventDefault()
      setAbierta(false)
      setActiva(-1)
    }
  }

  const aviso = !abierta
    ? ''
    : !suficiente
      ? `Escribe al menos ${minLetras} letras para buscar.`
      : cargando
        ? 'Buscando…'
        : resultados.length === 0
          ? modo === 'lista'
            ? 'Sin resultados. Solo se puede elegir de la lista.'
            : ''
          : `${resultados.length} resultado${resultados.length === 1 ? '' : 's'}${sinSenal ? ' (sin señal: copia del celular)' : ''}.`

  return (
    <div className="combo">
      <div className="combo-control">
        <input
          {...a11y}
          type="text"
          role="combobox"
          aria-autocomplete="list"
          aria-expanded={mostrar && resultados.length > 0}
          aria-controls={idLista}
          aria-activedescendant={mostrar && activa >= 0 ? `${base}-op-${activa}` : undefined}
          autoComplete="off"
          autoCapitalize="off"
          spellCheck={false}
          placeholder={placeholder}
          disabled={deshabilitado}
          value={texto}
          onChange={(e) => {
            setTexto(e.target.value)
            setAbierta(true)
            setActiva(-1)
          }}
          onFocus={() => setAbierta(true)}
          onBlur={() => {
            setAbierta(false)
            setActiva(-1)
            alSalir?.()
          }}
          onKeyDown={alTeclear}
        />
        {alLimpiar && !deshabilitado && (
          <button type="button" className="combo-limpiar" aria-label="Quitar selección" onClick={alLimpiar}>
            <Icono n="x" size={18} />
          </button>
        )}
      </div>
      <ul id={idLista} role="listbox" className="sugerencias combo-lista" hidden={!mostrar || resultados.length === 0}>
        {mostrar &&
          resultados.map((op, i) => (
            <li
              key={op.valor ?? op.etiqueta}
              id={`${base}-op-${i}`}
              role="option"
              aria-selected={i === activa}
              className={i === activa ? 'combo-activa' : undefined}
              // mousedown en vez de click: si no, el campo pierde el foco y se cierra la lista antes de elegir
              onMouseDown={(e) => {
                e.preventDefault()
                elegir(op)
              }}
            >
              <span>{op.etiqueta}</span>
              {op.detalle && <small>{op.detalle}</small>}
            </li>
          ))}
      </ul>
      <p className="oculto-visual" role="status" aria-live="polite">
        {aviso}
      </p>
      {abierta && aviso && (!suficiente || resultados.length === 0) && (
        <p className="ayuda combo-aviso" aria-hidden="true">
          {aviso}
        </p>
      )}
    </div>
  )
}
