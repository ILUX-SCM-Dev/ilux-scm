import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import Icono from '../componentes/Icono.jsx'
import Scanner from '../componentes/Scanner.jsx'
import { useApp } from '../contexto.jsx'
import Campo from '../componentes/campos/Campo.jsx'
import { porQueNoEsRemision, tokenDe } from '../recepcion/qr.js'

// Recibir (#48, D16): el conductor entrega el QR de la remisión y quien lo escanea con su sesión la recibe. También
// funciona sin señal con las remisiones en camino guardadas en el celular (D11)
export default function Recibir() {
  const { maestros } = useApp()
  const nav = useNavigate()
  const [camara, setCamara] = useState(false)
  const [texto, setTexto] = useState('')
  const [error, setError] = useState('')
  const abrir = (t) => {
    const no = porQueNoEsRemision(t)
    setError(no)
    if (!no) nav(`/r/${encodeURIComponent(tokenDe(t))}`)
  }
  const enCamino = maestros.remisiones || []
  return (
    <div className="stack">
      <div className="cab-pagina">
        <h1>Recibir una remisión</h1>
        <p>
          Escanea el código QR de la <strong>hoja de la remisión</strong> que trae el conductor. Está al final, abajo a
          la derecha. La hoja de la solicitud no tiene código QR.
        </p>
      </div>
      <section className="card stack">
        {camara ? (
          <Scanner onCodigo={abrir} onCerrar={() => setCamara(false)} />
        ) : (
          <button type="button" className="btn btn-pri" onClick={() => setCamara(true)}>
            <Icono n="scan" size={20} /> Escanear el código QR
          </button>
        )}
        {error && (
          <p className="msg-error" role="alert">
            <Icono n="alerta" size={20} />
            {error}
          </p>
        )}
        <form
          className="stack-sm"
          onSubmit={(e) => {
            e.preventDefault()
            abrir(texto)
          }}
        >
          <Campo etiqueta="¿No funciona la cámara? Pega aquí el enlace del código QR">
            {(a) => (
              <input
                {...a}
                value={texto}
                onChange={(e) => {
                  setTexto(e.target.value)
                  setError('')
                }}
                autoComplete="off"
                autoCapitalize="off"
              />
            )}
          </Campo>
          <div>
            <button className="btn btn-sec" disabled={!texto.trim()}>
              Abrir la remisión
            </button>
          </div>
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
