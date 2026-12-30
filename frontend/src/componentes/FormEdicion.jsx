import { useId } from 'react'
import Icono from './Icono.jsx'

// El formulario que se abre debajo de una fila (AUD-123). `edicion` es lo que devuelve useEdicion; los hijos son los
// campos. `fuera`: la fila ya no está en la lista de abajo.
export default function FormEdicion({ edicion, titulo, listo = true, fuera, onGuardar, children }) {
  const id = useId()
  const { error, guardando, cerrar, guardar } = edicion
  return (
    <form
      className="stack form-edicion"
      aria-labelledby={id}
      onSubmit={(e) => {
        e.preventDefault()
        guardar(onGuardar)
      }}
    >
      <h3 id={id}>
        <Icono n="lapiz" size={20} /> {titulo}
      </h3>
      {fuera && (
        <p className="msg-aviso">
          <Icono n="info" size={18} />
          Ya no sale en la lista de abajo, pero lo que escribiste sigue aquí. Guárdalo o cancela.
        </p>
      )}
      <div className="grid2">{children}</div>
      {error && (
        <p className="msg-error" role="alert">
          <Icono n="alerta" size={18} />
          {error}
        </p>
      )}
      <div className="fila-izq">
        <button className="btn btn-pri" disabled={!listo || guardando}>
          {guardando ? 'Guardando…' : 'Guardar'}
        </button>
        <button type="button" className="btn btn-sec" onClick={cerrar} disabled={guardando}>
          Cancelar
        </button>
      </div>
    </form>
  )
}
