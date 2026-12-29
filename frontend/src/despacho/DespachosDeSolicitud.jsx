import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, descargar } from '../api.js'
import Dialogo from '../componentes/Dialogo.jsx'
import Estado from '../componentes/Estado.jsx'
import Icono from '../componentes/Icono.jsx'
import { useConsultaVigente } from '../consultaVigente.js'
import { useApp } from '../contexto.jsx'
import { formatearDecimal, plural } from '../formato.js'
import { cantidadConUnidad, nombrador } from '../nombres.js'
import { seRecibe } from '../queSigue.js'
import { etiquetaUnidad, fmtFecha } from '../util.js'
import { useAviso } from '../vivo/useAviso.js'
import { useBase } from '../vivo/useBase.js'
import Tabla from '../componentes/Tabla.jsx'

const COLUMNAS = [
  ['Código', 'corto'],
  ['Elemento', 'nombre'],
  ['Unidad', 'corto'],
  ['Pedido', 'cantidad'],
  ['Enviado', 'cantidad'],
  ['Falta', 'cantidad'],
]

const CON_DESPACHO = ['AUTORIZADA', 'EN_PROCESO_DESPACHO', 'REMISIONADA']
const CON_SALDO = ['EN_PROCESO_DESPACHO', 'REMISIONADA']
const PREPARABLE = ['AUTORIZADA', 'EN_PROCESO_DESPACHO']
const num = (v) => formatearDecimal(Number(v))

// En el detalle de la solicitud: sus remisiones, el saldo entre todas ellas (#42) y, para almacén, preparar el
// despacho (#40) o cerrarlo sin otra remisión (#42). Requiere conexión. El operativo ve las de la suya, sin acciones.
export default function DespachosDeSolicitud({ s, onCambio }) {
  const { puede, online, avisar } = useApp()
  const nav = useNavigate()
  const [lista, setLista] = useState(null)
  const [saldo, setSaldo] = useState(null)
  const [abriendo, setAbriendo] = useState(false)
  const [cerrando, setCerrando] = useState(false)
  const propias = puede('remision.ver_propias') // AUD-106: el operativo ve las suyas, ya generadas
  const veLista = (puede('remision.ver_todas') || propias) && CON_DESPACHO.includes(s.estado)
  const veSaldo = CON_SALDO.includes(s.estado)

  const consulta = useConsultaVigente()
  const ids = useRef(new Set())

  // AUD-38: lista y saldo se piden juntos y solo vale la última consulta (una respuesta vieja no pisa una nueva)
  const cargar = useCallback(async () => {
    if (!online || (!veLista && !veSaldo)) return
    const turno = consulta.nueva()
    const [l, sd] = await Promise.all([
      veLista ? api.get(`/despachos/?solicitud=${s.id}`).catch(() => null) : null,
      veSaldo ? api.get(`/despachos/saldo/?solicitud=${s.id}`).catch(() => null) : null,
    ])
    if (!consulta.vigente(turno)) return
    const filas = l ? (l.results ?? l) : null
    ids.current = new Set((filas || []).map((r) => String(r.id)))
    setLista(filas)
    setSaldo(sd)
  }, [veLista, veSaldo, online, s.id, consulta])

  // Se vuelve a pedir cuando cambia la versión de la solicitud (otra remisión, preparar, descartar, cerrar)…
  useEffect(() => {
    cargar()
  }, [cargar, s.version])
  // …y cuando cambia una de sus remisiones (despachar) o llegan avisos de esta solicitud, también al reconectar
  useAviso(['remision.', 'solicitud.'], (m) => {
    if (m.tipo === 'reconexion' || String(m.id) === String(s.id) || ids.current.has(String(m.id))) cargar()
  })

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
      <h2 id="despachos-titulo">{lista?.length ? 'Remisiones de esta solicitud' : 'Despacho'}</h2>
      {!online && <p className="ayuda">Sin conexión: el despacho necesita señal.</p>}
      {veLista &&
        (lista?.length > 0 ? (
          <ul className="lista-remisiones">
            {lista.map((r) => (
              <li key={r.id}>
                <p>
                  <Link to={`/despachos/${r.id}`} className="nombre-remision">
                    {r.numero_texto ? `Remisión ${r.numero_texto}` : 'Remisión en preparación'}
                  </Link>{' '}
                  <Estado estado={r.estado} nombre={r.estado_nombre} />
                </p>
                <p>
                  <strong>{seRecibe(r.estado)}</strong>
                </p>
                <p className="muted">
                  {plural(r.total_elementos, 'elemento', 'elementos')}
                  {r.conductor && ` · la lleva ${r.conductor}`}
                  {r.es_ultima ? ' · es la última' : ''} · {r.creada_por_nombre},{' '}
                  {fmtFecha(r.generada_en || r.creada_en)}
                </p>
                {r.estado !== 'EN_PREPARACION' && (
                  <button
                    type="button"
                    className="btn btn-sec"
                    disabled={!online}
                    onClick={() => descargar(`/despachos/${r.id}/pdf/`).catch((e) => avisar(e.message, 'error'))}
                  >
                    <Icono n="pdf" size={18} /> PDF de la remisión {r.numero_texto}
                  </button>
                )}
              </li>
            ))}
          </ul>
        ) : (
          lista && (
            <p className="muted">
              {propias ? 'Almacén todavía no ha generado ninguna remisión.' : 'Todavía no hay despachos.'}
            </p>
          )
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
          onVerActual={() => {
            setCerrando(false)
            onCambio?.()
          }}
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
      <Tabla etiqueta="Saldo de la solicitud" columnas={COLUMNAS}>
        {saldo.elementos.map((f) => (
          <tr key={f.material}>
            <td>{f.codigo}</td>
            <td>
              {f.nombre}
              {Number(f.pedido) === 0 && <span className="pill pill-gray"> Agregado por almacén</span>}
            </td>
            <td>{etiquetaUnidad(f.unidad)}</td>
            <td>{num(f.pedido)}</td>
            <td>{num(f.enviado)}</td>
            <td>{Number(f.pendiente) > 0 ? <strong>{num(f.pendiente)}</strong> : num(f.pendiente)}</td>
          </tr>
        ))}
      </Tabla>
    </>
  )
}

// Lo que no se va a despachar, por su nombre (AUD-112): «Cable de prueba: 4 metros». Uno por línea: son nombres largos
export function SinEnviar({ filas, children }) {
  const nombre = nombrador(filas)
  return (
    <div className="msg-error">
      <Icono n="alerta" size={18} />
      <div>
        <p>Queda sin enviar:</p>
        <ul className="lista-simple">
          {filas.map((f) => (
            <li key={f.material}>
              {nombre(f)}: <strong>{cantidadConUnidad(f.queda, f.unidad)}</strong>
            </li>
          ))}
        </ul>
        {children}
      </div>
    </div>
  )
}

// AUD-35 / AUD-38: se cierra sobre el saldo que se vio al abrir, con esa versión de la solicitud. Si mientras tanto
// se generó otra remisión, se abrió una preparación o se cerró desde otro lado, la versión cambia: se avisa y no se
// confirma (el servidor también lo rechaza con 409)
function DialogoCerrar({ s, saldo, onCerrar, onHecho, onVerActual }) {
  const { base, cambio } = useBase(s)
  const saldoVisto = useRef(saldo).current
  const falta = saldoVisto.elementos.filter((f) => Number(f.pendiente) > 0)
  const [motivo, setMotivo] = useState('')
  const [error, setError] = useState('')
  const [enviando, setEnviando] = useState(false)
  const bloqueado = cambio && !enviando
  async function confirmar() {
    if (falta.length && !motivo.trim()) return setError('Todavía falta enviar algo: escribe por qué se cierra.')
    setEnviando(true)
    try {
      await api.post('/despachos/cerrar/', { solicitud: base.id, version: base.version, motivo: motivo.trim() })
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
        {bloqueado && (
          <div className="msg-error stack-sm" role="alert">
            <p>
              <Icono n="alerta" size={18} />
              El despacho de la solicitud cambió mientras tenías esto abierto (versión {base.version} → {s.version}). El
              saldo que ves puede no ser el actual.
            </p>
            <button type="button" className="btn btn-sec" onClick={onVerActual}>
              Cerrar y ver el saldo actual
            </button>
          </div>
        )}
        <p>
          La solicitud {s.numero_mostrado} queda «Remisionada completamente» sin generar otra remisión. No se puede
          deshacer.
        </p>
        {falta.length > 0 ? (
          <>
            <SinEnviar filas={falta.map((f) => ({ ...f, queda: f.pendiente }))} />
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
          <button type="button" className="btn btn-pri" onClick={confirmar} disabled={enviando || bloqueado}>
            {enviando ? 'Cerrando…' : 'Cerrar despacho'}
          </button>
        </div>
      </div>
    </Dialogo>
  )
}
