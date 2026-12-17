import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api.js'
import Icono from '../componentes/Icono.jsx'
import { useApp } from '../contexto.jsx'
import { fmtFecha } from '../util.js'

const CON_DESPACHO = ['AUTORIZADA', 'EN_PROCESO_DESPACHO', 'REMISIONADA']
const PREPARABLE = ['AUTORIZADA', 'EN_PROCESO_DESPACHO']

// En el detalle de la solicitud: sus despachos y, para almacén, el botón para prepararlo (#40). Requiere conexión.
export default function DespachosDeSolicitud({ s }) {
  const { puede, online, avisar } = useApp()
  const nav = useNavigate()
  const [lista, setLista] = useState(null)
  const [abriendo, setAbriendo] = useState(false)
  const ve = puede('remision.ver_todas') && CON_DESPACHO.includes(s.estado)

  useEffect(() => {
    if (!ve || !online) return
    let vivo = true
    api
      .get(`/despachos/?solicitud=${s.id}`)
      .then((r) => vivo && setLista(r.results ?? r))
      .catch(() => vivo && setLista(null))
    return () => {
      vivo = false
    }
  }, [ve, online, s.id, s.version])

  if (!ve) return null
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
      {lista?.length > 0 ? (
        <ul className="historial">
          {lista.map((r) => (
            <li key={r.id}>
              <Link to={`/despachos/${r.id}`}>{r.numero_texto ? `Remisión ${r.numero_texto}` : 'Preparación'}</Link> ·{' '}
              {r.estado_nombre} · {r.total_elementos} elementos · {r.creada_por_nombre}, {fmtFecha(r.creada_en)}
            </li>
          ))}
        </ul>
      ) : (
        lista && <p className="muted">Todavía no hay despachos.</p>
      )}
      {prepara && (
        <div className="fila-botones">
          <button type="button" className="btn btn-pri" onClick={preparar} disabled={!online || abriendo}>
            <Icono n="caja" size={18} /> {abierta ? 'Seguir preparando' : 'Preparar despacho'}
          </button>
        </div>
      )}
    </section>
  )
}
