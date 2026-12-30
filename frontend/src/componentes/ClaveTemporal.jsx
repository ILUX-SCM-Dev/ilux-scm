import { useState } from 'react'
import Dialogo from './Dialogo.jsx'

// AUD-132: la clave temporal se ve una sola vez, así que sale al frente, esté donde esté la persona en la página. No se
// cierra con Escape ni al tocar por fuera: solo con «Ya la anoté».
export default function ClaveTemporal({ nombre, username, clave, onAnotada }) {
  const [copia, setCopia] = useState('')
  async function copiar() {
    try {
      await navigator.clipboard.writeText(clave)
      setCopia('Copiada.')
    } catch {
      setCopia('No se pudo copiar. Anótala en un papel.') // sin permiso, o el sitio no abre con https
    }
  }
  const titulo = `Clave temporal de ${nombre}`
  return (
    <Dialogo titulo={titulo} foco="caja">
      <h2>{titulo}</h2>
      <p>
        Usuario: <strong>{username}</strong>
      </p>
      <p className="clave-temporal">{clave}</p>
      <p>
        Anótala o cópiala y entrégasela. No se vuelve a mostrar. Al entrar, la app le pide crear su propia contraseña.
      </p>
      <p role="status">{copia}</p>
      <div className="fila-botones">
        <button type="button" className="btn btn-sec" onClick={copiar}>
          Copiar
        </button>
        <button type="button" className="btn btn-pri" onClick={onAnotada}>
          Ya la anoté
        </button>
      </div>
    </Dialogo>
  )
}
