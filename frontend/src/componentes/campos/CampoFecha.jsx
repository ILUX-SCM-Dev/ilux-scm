import Campo from './Campo.jsx'

// Fecha sin hora (§6.1: fecha requerida). Usa el selector nativo: en el celular abre el calendario del sistema.
// `valor` es "AAAA-MM-DD" o null. `min`/`max` en el mismo formato; `hoy()` sirve para "no antes de hoy".
export default function CampoFecha({ etiqueta, valor, onCambio, min, max, ayuda, error, requerido, ...resto }) {
  const fuera = valor && ((min && valor < min) || (max && valor > max))
  const propio = fuera
    ? min && valor < min
      ? 'La fecha es anterior a la permitida.'
      : 'La fecha es posterior a la permitida.'
    : ''
  return (
    <Campo etiqueta={etiqueta} ayuda={ayuda} error={error || propio} requerido={requerido}>
      {(a11y) => (
        <input
          {...a11y}
          {...resto}
          type="date"
          value={valor || ''}
          min={min}
          max={max}
          onChange={(e) => onCambio?.(e.target.value || null)}
        />
      )}
    </Campo>
  )
}
