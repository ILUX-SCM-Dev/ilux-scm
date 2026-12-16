import { useId } from 'react'
import Icono from '../Icono.jsx'

// Envoltura común (#24): etiqueta, ayuda y error ligados al control para el lector de pantalla.
// `children` es una función que recibe las props de accesibilidad que debe poner en su control.
export default function Campo({ etiqueta, ayuda, error, requerido, className = '', children }) {
  const id = useId()
  const idAyuda = ayuda ? `${id}-ayuda` : undefined
  const idError = error ? `${id}-error` : undefined
  const describedBy = [idAyuda, idError].filter(Boolean).join(' ') || undefined
  return (
    <div className={`campo ${error ? 'campo-con-error' : ''} ${className}`.trim()}>
      <label htmlFor={id} className="campo-etiqueta">
        {etiqueta}
        {requerido && (
          <span className="campo-requerido" aria-hidden="true">
            {' '}
            *
          </span>
        )}
      </label>
      {children({
        id,
        'aria-describedby': describedBy,
        'aria-invalid': error ? true : undefined,
        'aria-required': requerido || undefined,
      })}
      {ayuda && (
        <p id={idAyuda} className="ayuda">
          {ayuda}
        </p>
      )}
      {error && (
        <p id={idError} className="msg-error">
          <Icono n="alerta" size={16} />
          {error}
        </p>
      )}
    </div>
  )
}
