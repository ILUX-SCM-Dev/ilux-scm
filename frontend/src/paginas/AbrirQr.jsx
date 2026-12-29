import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api.js'
import Icono from '../componentes/Icono.jsx'
import { useApp } from '../contexto.jsx'
import RecibirRemision from '../recepcion/RecibirRemision.jsx'

// QR del PDF de la remisión (#45): un identificador firmado que solo se abre con sesión. Quien recibe (Operativo e
// Ingeniería, D16) llega a recibirla (#48); quien ve los despachos va a la remisión
export default function AbrirQr() {
  const { token } = useParams()
  const { puede } = useApp()
  if (puede('remision.recibir')) return <RecibirRemision key={token} token={token} />
  return <AbrirDespacho token={token} puede={puede} />
}

function AbrirDespacho({ token, puede }) {
  const nav = useNavigate()
  const [error, setError] = useState('')
  useEffect(() => {
    if (!puede('remision.ver_todas')) {
      setError('Tu perfil no recibe ni ve remisiones.')
      return
    }
    api
      .get(`/despachos/qr/${encodeURIComponent(token)}/`)
      .then((r) => nav(`/despachos/${r.id}`, { replace: true }))
      .catch((e) => setError(e.message))
  }, [token, puede, nav])
  return error ? (
    <div className="stack">
      <p className="msg-error" role="alert">
        <Icono n="alerta" size={18} />
        {error}
      </p>
      <Link to="/">Ir al inicio</Link>
    </div>
  ) : (
    <p className="muted">Abriendo la remisión…</p>
  )
}
