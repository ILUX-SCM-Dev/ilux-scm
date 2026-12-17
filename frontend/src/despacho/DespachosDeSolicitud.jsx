import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api.js'
import Dialogo from '../componentes/Dialogo.jsx'
import Icono from '../componentes/Icono.jsx'
import { useApp } from '../contexto.jsx'
import { formatearDecimal } from '../formato.js'
import { etiquetaUnidad, fmtFecha } from '../util.js'

const CON_DESPACHO = ['AUTORIZADA', 'EN_PROCESO_DESPACHO', 'REMISIONADA']
const CON_SALDO = ['EN_PROCESO_DESPACHO', 'REMISIONADA']
const PREPARABLE = ['AUTORIZADA', 'EN_PROCESO_DESPACHO']
const num = (v) => formatearDecimal(Number(v))

// En el detalle de la solicitud: sus remisiones, el saldo entre todas ellas (#42) y, para almacén, preparar el
// despacho (#40) o cerrarlo sin otra remisión (#42). Requiere conexión. El operativo ve el saldo de la suya.
export default function DespachosDeSolicitud({ s, onCambio }) {
  const { puede, online, avisar } = useApp()
  const nav = useNavigate()
  const [lista, setLista] = useState(null)
  const [saldo, setSaldo] = useState(null)
  const [abriendo, setAbriendo] = useState(false)
  const [cerrando, setCerrando] = useState(false)
  const veLista = puede('remision.ver_todas') && CON_DESPACHO.includes(s.estado)
  const veSaldo = CON_SALDO.includes(s.estado)

  useEffect(() => {
    if (!online || (!veLista && !veSaldo)) return
    let vivo = true
    if (veLista)
      api
        .get(`/despachos/?solicitud=${s.id}`)
        .then((r) => vivo && setLista(r.results ?? r))
        .catch(() => vivo && setLista(null))
    if (veSaldo)
      api
        .get(`/despachos/saldo/?solicitud=${s.id}`)
        .then((r) => vivo && setSaldo(r))
        .catch(() => vivo && setSaldo(null))
    return () => {
      vivo = false
    }
  }, [veLista, veSaldo, online, s.id, s.version])

  if (!veLista && !veSaldo) return null
  const abierta = lista?.find((r) => r.estado === 'EN_PREPARACION')
  const prepara = puede('remision.preparar') && PREPARABLE.includes(s.estado)

  async function preparar() {
    setAbriendo(true)
    try {
      const r = await api.post('/despachos/', { solicitud: s.id })
      nav(`/despachos/${r.id}`)
    } catch (e) {
      avisar(e.message, 'error')
      setAbriendo(false)
    }
  }

  return (
    <section className="card stack-sm" aria-labelledby="despachos-titulo">
      <h2 id="despachos-titulo">Despacho</h2>
      {!online && <p className="ayuda">Sin conexión: el despacho necesita señal.</p>}
      {veLista &&
        (lista?.length > 0 ? (
          <ul className="historial">
            {lista.map((r) => (
              <li key={r.id}>
                <Link to={`/despachos/${r.id}`}>{r.numero_texto ? `Remisión ${r.numero_texto}` : 'Preparación'}</Link> ·{' '}
                {r.estado_nombre}
                {r.conductor && ` · lleva ${r.conductor}`}
                {r.es_ultima ? ' · última' : ''} · {r.total_elementos} elementos · {r.creada_por_nombre},{' '}
                {fmtFecha(r.generada_en || r.creada_en)}
              </li>
            ))}
          </ul>
        ) : (
          lista && <p className="muted">Todavía no hay despachos.</p>
        ))}
      {saldo && <Saldo saldo={saldo} />}
      {(prepara || saldo?.puede_cerrar) && (
        <div className="fila-botones">
          {saldo?.puede_cerrar && (
            <button type="button" className="btn btn-sec" onClick={() => setCerrando(true)} disabled={!online}>
              Cerrar despacho
            </button>
          )}
          {prepara && (
            <button type="button" className="btn btn-pri" onClick={preparar} disabled={!online || abriendo}>
              <Icono n="caja" size={18} /> {abierta ? 'Seguir preparando' : 'Preparar despacho'}
            </button>
          )}
        </div>
      )}
      {cerrando && (
        <DialogoCerrar
          s={s}
          saldo={saldo}
          onCerrar={() => setCerrando(false)}
          onHecho={() => {
            setCerrando(false)
            avisar('Despacho cerrado: la solicitud quedó remisionada completamente', 'ok')
            onCambio?.()
          }}
        />
      )}
    </section>
  )
}

// Saldo por elemento entre todas las remisiones generadas (columna P del formato)
function Saldo({ saldo }) {
  if (!saldo.elementos.length) return null
  return (
    <>
      <h3>
        Enviado y pendiente ({saldo.remisiones} {saldo.remisiones === 1 ? 'remisión' : 'remisiones'})
      </h3>
      <div className="tabla-scroll" role="region" aria-label="Saldo de la solicitud" tabIndex={0}>
        <table className="tabla">
          <thead>
            <tr>
              <th>Código</th>
              <th>Elemento</th>
              <th>Unidad</th>
              <th className="num">Pedido</th>
              <th className="num">Enviado</th>
              <th className="num">Falta</th>
            </tr>
          </thead>
          <tbody>
            {saldo.elementos.map((f) => (
              <tr key={f.material}>
                <td>{f.codigo}</td>
                <td>
                  {f.nombre}
                  {Number(f.pedido) === 0 && <span className="pill pill-gray"> Agregado por almacén</span>}
                </td>
                <td>{etiquetaUnidad(f.unidad)}</td>
                <td className="num">{num(f.pedido)}</td>
                <td className="num">{num(f.enviado)}</td>
                <td className="num">
                  {Number(f.pendiente) > 0 ? <strong>{num(f.pendiente)}</strong> : num(f.pendiente)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}

function DialogoCerrar({ s, saldo, onCerrar, onHecho }) {
  const falta = saldo.elementos.filter((f) => Number(f.pendiente) > 0)
  const [motivo, setMotivo] = useState('')
  const [error, setError] = useState('')
  const [enviando, setEnviando] = useState(false)
  async function confirmar() {
    if (falta.length && !motivo.trim()) return setError('Todavía falta enviar algo: escribe por qué se cierra.')
    setEnviando(true)
    try {
      await api.post('/despachos/cerrar/', { solicitud: s.id, version: s.version, motivo: motivo.trim() })
      onHecho()
    } catch (e) {
      setError(e.message)
      setEnviando(false)
    }
  }
  return (
    <Dialogo titulo="Cerrar el despacho" onCerrar={() => !enviando && onCerrar()}>
      <div className="stack">
        <h2>Cerrar el despacho</h2>
        <p>
          La solicitud {s.numero_mostrado} queda «Remisionada completamente» sin generar otra remisión. No se puede
          deshacer.
        </p>
        {falta.length > 0 ? (
          <>
            <p className="msg-error">
              <Icono n="alerta" size={18} />
              Queda sin enviar: {falta.map((f) => `${f.codigo} × ${num(f.pendiente)}`).join(', ')}.
            </p>
            <label>
              Motivo
              <textarea value={motivo} onChange={(e) => setMotivo(e.target.value)} rows={3} maxLength={1000} />
            </label>
          </>
        ) : (
          <p className="ayuda">Ya se envió todo lo que pidió la solicitud.</p>
        )}
        {error && (
          <p className="msg-error" role="alert">
            <Icono n="alerta" size={18} />
            {error}
          </p>
        )}
        <div className="fila-botones">
          <button type="button" className="btn btn-sec" onClick={onCerrar} disabled={enviando}>
            Volver
          </button>
          <button type="button" className="btn btn-pri" onClick={confirmar} disabled={enviando}>
            {enviando ? 'Cerrando…' : 'Cerrar despacho'}
          </button>
        </div>
      </div>
    </Dialogo>
  )
}
