import { useState } from 'react'
import Campo from './Campo.jsx'

// Contraseña con un botón de texto para verla mientras se escribe (AUD-117). `describe`: id de otra explicación
export default function CampoClave({ etiqueta, ayuda, error, requerido, describe, value, onChange, autoComplete }) {
  const [visible, setVisible] = useState(false)
  return (
    <Campo etiqueta={etiqueta} ayuda={ayuda} error={error} requerido={requerido}>
      {(a11y) => (
        <div className="campo-clave">
          <input
            {...a11y}
            aria-describedby={[describe, a11y['aria-describedby']].filter(Boolean).join(' ') || undefined}
            type={visible ? 'text' : 'password'}
            value={value}
            onChange={(e) => onChange(e.target.value)}
            autoComplete={autoComplete}
            autoCapitalize="off"
            autoCorrect="off"
            spellCheck={false}
          />
          <button type="button" className="btn btn-sec" onClick={() => setVisible(!visible)}>
            {visible ? 'Ocultar' : 'Mostrar'}
            <span className="oculto-visual"> lo escrito en {etiqueta}</span>
          </button>
        </div>
      )}
    </Campo>
  )
}
