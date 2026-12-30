import { useEffect } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api.js'
import Icono from '../componentes/Icono.jsx'
import { useApp } from '../contexto.jsx'
import { BotonSoporte } from '../despacho/AccionesRemision.jsx'
import { CAIDAS } from '../sinconexion/cola.js'
import { useAviso } from '../vivo/useAviso.js'

// Lo que se ve después de firmar. AUD-126: si la recepción quedó en Pendientes, la cola la envía al volver la señal y
// la quita, o la deja con el motivo si el servidor la rechazó. `hecho`: { enviada, accion } (accion: su UUID en la cola)
export default function ResultadoRecepcion({ rem, token, hecho, alConfirmar }) {
  const { online, avisar, cola } = useApp()
  const pendiente = hecho.enviada ? null : cola.find((a) => a.id === hecho.accion)
  const rechazada = CAIDAS.includes(pendiente?.estado)
  // Que ya no esté en la cola no basta para decir «Recibida»: se confirma con el servidor. Si no responde, se vuelve a
  // preguntar con el próximo aviso o al volver la señal
  const porConfirmar = !hecho.enviada && !pendiente
  const confirmar = async () => {
    const r = await api.get(`/recepciones/remision/${encodeURIComponent(token)}/`).catch(() => null)
    if (r?.recepcion) alConfirmar(r)
  }
  useEffect(() => {
    if (porConfirmar && online) confirmar()
  }, [porConfirmar, online]) // eslint-disable-line react-hooks/exhaustive-deps
  useAviso(['remision.cambio'], () => {
    if (porConfirmar) confirmar()
  })

  return (
    <div className="stack" role="status">
      <h1>Remisión {rem.numero_texto}</h1>
      {rechazada ? (
        <>
          <p className="msg-error">
            <Icono n="alerta" size={18} />
            No se pudo guardar tu recepción. Motivo: {pendiente.error}
          </p>
          <p>Tu firma no quedó en el sistema. Si crees que es un error, habla con almacén.</p>
        </>
      ) : (
        <p>
          <Icono n="check" size={18} />{' '}
          {hecho.enviada
            ? 'Recibida y firmada.'
            : 'Firmada sin señal: quedó en Pendientes y se envía sola al volver la señal (si otra persona la firmó antes, te avisamos).'}
        </p>
      )}
      {hecho.enviada && rem.recepcion && (
        <BotonSoporte rec={rem.recepcion} online={online} onError={(m) => avisar(m, 'error')} />
      )}
      <div className="fila-izq">
        {rechazada && (
          <Link className="btn btn-sec" to="/pendientes">
            Verla en Pendientes
          </Link>
        )}
        <Link className="btn btn-sec" to="/recibir">
          Escanear otra
        </Link>
      </div>
    </div>
  )
}
