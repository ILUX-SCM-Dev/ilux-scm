import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import Icono from '../componentes/Icono.jsx'
import Scanner from '../componentes/Scanner.jsx'
import { useApp } from '../contexto.jsx'
import { tokenDe } from '../recepcion/qr.js'

// Recibir (#48, D16): el conductor entrega el QR de la remisión y quien lo escanea con su sesión la recibe. También
// funciona sin señal con las remisiones en camino guardadas en el celular (D11)
export default function Recibir() {
  const { maestros } = useApp()
  const nav = useNavigate()
  const [camara, setCamara] = useState(false)
  const [texto, setTexto] = useState('')
  const abrir = (t) => {
    const token = tokenDe(t)
    if (token) nav(`/r/${encodeURIComponent(token)}`)
  }
  const enCamino = maestros.remisiones || []
  return (
    <div className="stack">
      <div className="cab-pagina">
        <h1>Recibir una remisión</h1>
        <p className="muted">Escanea el QR del documento que te entrega el conductor.</p>
      </div>
      <section className="card stack">
        {camara ? (
          <Scanner onCodigo={abrir} onCerrar={() => setCamara(false)} />
        ) : (
          <button type="button" className="btn btn-pri" onClick={() => setCamara(true)}>
            <Icono n="scan" size={18} /> Escanear el QR
          </button>
        )}
        <form
          className="fila-izq"
          onSubmit={(e) => {
            e.preventDefault()
            abrir(texto)
          }}
        >
          <label className="oculto-visual" htmlFor="codigo-qr">
            Código del QR
          </label>
          <input
            id="codigo-qr"
            placeholder="O pega aquí el enlace del QR"
            value={texto}
            onChange={(e) => setTexto(e.target.value)}
            autoComplete="off"
          />
          <button className="btn btn-sec" disabled={!texto.trim()}>
            Abrir
          </button>
        </form>
      </section>
      <p className="ayuda">
        {enCamino.length
          ? `Este celular tiene ${enCamino.length === 1 ? '1 remisión en camino guardada' : `${enCamino.length} remisiones en camino guardadas`} para recibir sin señal.`
          : 'No hay remisiones en camino guardadas en este celular.'}
      </p>
    </div>
  )
}
