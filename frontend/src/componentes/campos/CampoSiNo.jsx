import { useId } from 'react'

// Sí / No (§6.3: vehículo de la empresa, viáticos). Dos radios nativos dentro de un fieldset: el teclado
// (flechas) y el lector de pantalla los entienden sin código extra. `valor` es true, false o null (sin elegir).
export default function CampoSiNo({ etiqueta, valor, onCambio, ayuda, error, requerido, deshabilitado }) {
  const id = useId()
  const nombre = `sino-${id}`
  const describedBy = [ayuda && `${id}-ayuda`, error && `${id}-error`].filter(Boolean).join(' ') || undefined
  return (
    <fieldset
      className={`campo campo-sino ${error ? 'campo-con-error' : ''}`}
      aria-describedby={describedBy}
      aria-invalid={error ? true : undefined}
      disabled={deshabilitado}
    >
      <legend className="campo-etiqueta">
        {etiqueta}
        {requerido && <span aria-hidden="true"> *</span>}
      </legend>
      <div className="sino-opciones">
        {[
          [true, 'Sí'],
          [false, 'No'],
        ].map(([v, texto]) => (
          <label key={texto} className={`sino-opcion ${valor === v ? 'sino-activa' : ''}`}>
            <input
              type="radio"
              name={nombre}
              checked={valor === v}
              onChange={() => onCambio?.(v)}
              required={requerido}
            />
            {texto}
          </label>
        ))}
      </div>
      {ayuda && (
        <p id={`${id}-ayuda`} className="ayuda">
          {ayuda}
        </p>
      )}
      {error && (
        <p id={`${id}-error`} className="msg-error">
          {error}
        </p>
      )}
    </fieldset>
  )
}
