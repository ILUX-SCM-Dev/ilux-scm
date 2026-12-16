import { useState } from 'react'
import { api } from '../api.js'
import { useApp } from '../contexto.jsx'
import Icono from '../componentes/Icono.jsx'
import { Campo } from '../componentes/campos/index.js'

// Cambiar la propia contraseña (#20). Obligatorio al entrar con una clave temporal: hasta cambiarla, la API
// solo deja usar /api/auth/.
export default function CambiarClave({ obligatorio = false }) {
  const { user, actualizarUsuario, salir, avisar, cargarMaestros } = useApp()
  const [actual, setActual] = useState('')
  const [nueva, setNueva] = useState('')
  const [repetir, setRepetir] = useState('')
  const [error, setError] = useState('')
  const [ocupado, setOcupado] = useState(false)
  const distintas = repetir && nueva !== repetir

  async function enviar(e) {
    e.preventDefault()
    if (distintas) return
    setOcupado(true)
    setError('')
    try {
      const r = await api.post('/auth/cambiar-clave/', { actual, nueva })
      actualizarUsuario(r.user)
      setActual('')
      setNueva('')
      setRepetir('')
      avisar('Contraseña actualizada.')
      cargarMaestros?.()
    } catch (err) {
      setError(err.message)
    } finally {
      setOcupado(false)
    }
  }

  return (
    <div className="stack" style={{ maxWidth: 520 }}>
      <div className="cab-pagina">
        <h1>{obligatorio ? 'Crea tu contraseña' : 'Cambiar mi contraseña'}</h1>
        <p className="muted">
          {obligatorio
            ? `Hola, ${user.nombre}. Entraste con una contraseña temporal: cámbiala por una que solo tú conozcas.`
            : 'Mínimo 10 caracteres; que no sea solo números ni se parezca a tu usuario.'}
        </p>
      </div>
      <form className="card stack" onSubmit={enviar}>
        <Campo etiqueta={obligatorio ? 'Contraseña temporal' : 'Contraseña actual'} requerido>
          {(a11y) => (
            <input
              {...a11y}
              type="password"
              autoComplete="current-password"
              value={actual}
              onChange={(e) => setActual(e.target.value)}
            />
          )}
        </Campo>
        <Campo etiqueta="Nueva contraseña" requerido ayuda="Mínimo 10 caracteres.">
          {(a11y) => (
            <input
              {...a11y}
              type="password"
              autoComplete="new-password"
              minLength={10}
              value={nueva}
              onChange={(e) => setNueva(e.target.value)}
            />
          )}
        </Campo>
        <Campo etiqueta="Repite la nueva contraseña" requerido error={distintas ? 'No coincide con la nueva.' : ''}>
          {(a11y) => (
            <input
              {...a11y}
              type="password"
              autoComplete="new-password"
              value={repetir}
              onChange={(e) => setRepetir(e.target.value)}
            />
          )}
        </Campo>
        {error && (
          <p className="msg-error" role="alert">
            <Icono n="alerta" size={18} />
            {error}
          </p>
        )}
        <div className="fila-izq">
          <button className="btn btn-pri" disabled={ocupado || !actual || !nueva || distintas}>
            {ocupado ? 'Guardando…' : 'Guardar contraseña'}
          </button>
          {obligatorio && (
            <button type="button" className="btn btn-sec" onClick={salir}>
              Salir
            </button>
          )}
        </div>
      </form>
    </div>
  )
}
