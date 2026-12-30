import { useState } from 'react'
import { formatearDecimal, formatearEntero, leerDecimal, leerEntero, puntosDelCampo } from '../../formato.js'
import Campo from './Campo.jsx'

// Número entero con separador de miles, sin decimales (§6.1, §6.3). `destacado` lo muestra en rojo y negrita
// (número de servicio). `valor` es número o null; `onCambio` recibe número o null.
// AUD-120: «1,5» o «1.5» se deja como se escribió, con su error y sin valor; nunca se vuelve 15.
export function CampoEntero({
  etiqueta,
  valor,
  onCambio,
  min,
  max,
  destacado,
  ayuda,
  error,
  requerido,
  onValidez, // (válido) => …: avisa si lo escrito no es un entero
  ...resto
}) {
  const [texto, setTexto] = useState(() => formatearEntero(valor))
  const [anterior, setAnterior] = useState(valor)
  // Si el valor cambia desde afuera (cargar la solicitud), se muestra el nuevo
  if (valor !== anterior) {
    setAnterior(valor)
    if (valor !== leerEntero(texto)) setTexto(formatearEntero(valor))
  }

  const n = leerEntero(texto)
  const propio = Number.isNaN(n)
    ? 'Escribe un número entero, sin decimales.'
    : n !== null && min !== undefined && n < min
      ? `Debe ser ${formatearEntero(min)} o más.`
      : n !== null && max !== undefined && n > max
        ? `Debe ser ${formatearEntero(max)} o menos.`
        : ''

  function cambiar(e) {
    // Los puntos de miles se ponen solos mientras se escribe
    let t = e.target.value.replace(/[^\d.,]/g, '')
    if (puntosDelCampo(texto, t)) t = t.replace(/\./g, '')
    const leido = leerEntero(t)
    const valido = !Number.isNaN(leido)
    const nuevo = valido ? leido : null
    setTexto(valido ? formatearEntero(leido) : t)
    setAnterior(nuevo)
    onValidez?.(valido)
    onCambio?.(nuevo)
  }

  return (
    <Campo etiqueta={etiqueta} ayuda={ayuda} error={error || propio} requerido={requerido}>
      {(a11y) => (
        <input
          {...a11y}
          {...resto}
          type="text"
          inputMode="numeric"
          autoComplete="off"
          className={`campo-numero ${destacado ? 'campo-destacado' : ''}`}
          value={texto}
          onChange={cambiar}
        />
      )}
    </Campo>
  )
}

// Número con decimales, por ejemplo 1,5 horas (§6.3). Acepta coma o punto. Se formatea al salir del campo.
export function CampoDecimal({
  etiqueta,
  valor,
  onCambio,
  decimales = 2,
  min,
  max,
  ayuda,
  error,
  requerido,
  onValidez, // (válido) => …: avisa si el texto escrito no es un número (el valor anterior no se cambia)
  ...resto
}) {
  const [texto, setTexto] = useState(() => formatearDecimal(valor, decimales))
  const [anterior, setAnterior] = useState(valor)
  if (valor !== anterior) {
    setAnterior(valor)
    if (valor !== leerDecimal(texto, decimales)) setTexto(formatearDecimal(valor, decimales))
  }

  const n = leerDecimal(texto, decimales)
  const propio = Number.isNaN(n)
    ? `Número no válido (máximo ${decimales} decimales, con coma).`
    : n !== null && min !== undefined && n < min
      ? `Debe ser ${formatearDecimal(min)} o más.`
      : n !== null && max !== undefined && n > max
        ? `Debe ser ${formatearDecimal(max)} o menos.`
        : ''

  function cambiar(e) {
    const t = e.target.value.replace(/[^\d.,]/g, '')
    setTexto(t)
    const nuevo = leerDecimal(t, decimales)
    onValidez?.(!Number.isNaN(nuevo))
    if (!Number.isNaN(nuevo)) {
      setAnterior(nuevo)
      onCambio?.(nuevo)
    }
  }

  function salir() {
    const nuevo = leerDecimal(texto, decimales)
    if (!Number.isNaN(nuevo)) setTexto(formatearDecimal(nuevo, decimales))
  }

  return (
    <Campo etiqueta={etiqueta} ayuda={ayuda} error={error || propio} requerido={requerido}>
      {(a11y) => (
        <input
          {...a11y}
          {...resto}
          type="text"
          inputMode="decimal"
          autoComplete="off"
          className="campo-numero"
          value={texto}
          onChange={cambiar}
          onBlur={salir}
        />
      )}
    </Campo>
  )
}
