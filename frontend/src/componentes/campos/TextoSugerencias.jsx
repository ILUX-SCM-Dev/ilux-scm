import Campo from './Campo.jsx'
import Combo from './Combo.jsx'

// Texto libre con sugerencias de valores ya usados (D15: nombre del conductor). Se puede escribir cualquier cosa;
// las sugerencias solo ahorran tiempo y evitan escribir el mismo nombre de tres formas.
// `valor` es el texto; `onCambio(texto)` en cada tecla. `sugerencias`: lista de textos.
export default function TextoSugerencias({
  etiqueta,
  valor = '',
  onCambio,
  sugerencias = [],
  buscar,
  minLetras = 2,
  maxLargo = 150,
  placeholder,
  ayuda,
  error,
  requerido,
  deshabilitado,
}) {
  const opciones = sugerencias.map((s) => ({ valor: s, etiqueta: s }))
  return (
    <Campo etiqueta={etiqueta} ayuda={ayuda} error={error} requerido={requerido}>
      {(a11y) => (
        <Combo
          modo="libre"
          a11y={{ ...a11y, maxLength: maxLargo }}
          texto={valor}
          setTexto={(t) => onCambio?.(t)}
          opciones={opciones}
          buscar={buscar ? async (q) => (await buscar(q)).map((s) => ({ valor: s, etiqueta: s })) : undefined}
          minLetras={minLetras}
          placeholder={placeholder}
          deshabilitado={deshabilitado}
          alElegir={(op) => onCambio?.(op.etiqueta)}
          // Al salir se quitan espacios sobrantes: "  Juan  Pérez " -> "Juan Pérez"
          alSalir={() => {
            const limpio = valor.replace(/\s+/g, ' ').trim()
            if (limpio !== valor) onCambio?.(limpio)
          }}
        />
      )}
    </Campo>
  )
}
