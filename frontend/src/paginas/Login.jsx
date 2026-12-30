import { useState } from 'react'
import { useApp } from '../contexto.jsx'
import Icono from '../componentes/Icono.jsx'
import PantallaAcceso from '../componentes/PantallaAcceso.jsx'
import Campo from '../componentes/campos/Campo.jsx'
import CampoClave from '../componentes/campos/CampoClave.jsx'

export default function Login() {
  const { login } = useApp()
  const [u, setU] = useState('')
  const [p, setP] = useState('')
  const [error, setError] = useState('')
  const [cargando, setCargando] = useState(false)

  async function enviar(e) {
    e.preventDefault()
    setError('')
    setCargando(true)
    try {
      await login(u, p)
    } catch (err) {
      setError(err.sinConexion ? 'No hay conexión con el servidor. Revisa la señal e intenta de nuevo.' : err.message)
    } finally {
      setCargando(false)
    }
  }

  return (
    <PantallaAcceso
      onSubmit={enviar}
      titulo={
        <div className="cab-pagina">
          <h1>Ingresar al sistema</h1>
          <p className="muted">Sistema de Control de Materiales (SCM)</p>
        </div>
      }
    >
      <Campo etiqueta="Usuario">
        {(a11y) => (
          <input
            {...a11y}
            value={u}
            onChange={(e) => setU(e.target.value)}
            autoCapitalize="off"
            autoComplete="username"
            autoFocus
          />
        )}
      </Campo>
      <CampoClave etiqueta="Contraseña" value={p} onChange={setP} autoComplete="current-password" />
      {error && (
        <p className="msg-error" role="alert">
          <Icono n="alerta" size={20} />
          {error}
        </p>
      )}
      <button className="btn btn-pri ancho" disabled={cargando || !u || !p}>
        {cargando ? 'Ingresando…' : 'Ingresar'}
      </button>
      <p className="acceso-nota">
        ¿Olvidaste tu contraseña? Pídele una clave nueva a la líder de servicios o al administrador.
      </p>
      <p className="acceso-nota">¿Necesitas acceso? Solicítalo al administrador del sistema.</p>
    </PantallaAcceso>
  )
}
