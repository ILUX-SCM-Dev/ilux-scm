import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api.js'
import Icono from '../componentes/Icono.jsx'
import { useApp } from '../contexto.jsx'

// QR del PDF de la remisión (#45): un identificador firmado que solo se abre con sesión. Quien ve los despachos va a
// la remisión; recibir desde aquí llega con el #48
export default function AbrirQr() {
  const { token } = useParams()
  const { puede } = useApp()
  const nav = useNavigate()
  const [error, setError] = useState('')
  useEffect(() => {
    if (!puede('remision.ver_todas')) {
      setError('Recibir una remisión escaneando su QR llega en la próxima versión.')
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
