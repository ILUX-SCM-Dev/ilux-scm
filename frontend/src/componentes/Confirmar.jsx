import { useState } from 'react'
import Dialogo from './Dialogo.jsx'

// Pregunta antes de hacer algo que no se nota o que cuesta deshacer: el título dice qué y a quién, el texto dice qué va
// a pasar y el botón repite la acción. El cursor queda en «Cancelar».
export default function Confirmar({ titulo, children, boton, peligro, onConfirmar, onCerrar }) {
  const [enviando, setEnviando] = useState(false)
  async function confirmar() {
    setEnviando(true)
    try {
      await onConfirmar()
    } finally {
      onCerrar()
    }
  }
  return (
    <Dialogo titulo={titulo} onCerrar={() => !enviando && onCerrar()}>
      <h2>{titulo}</h2>
      {children}
      <div className="fila-botones">
        <button type="button" className="btn btn-sec" onClick={onCerrar} disabled={enviando}>
          Cancelar
        </button>
        <button
          type="button"
          className={peligro ? 'btn btn-bad' : 'btn btn-pri'}
          onClick={confirmar}
          disabled={enviando}
        >
          {enviando ? 'Un momento…' : boton}
        </button>
      </div>
    </Dialogo>
  )
}
