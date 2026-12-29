import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api.js'
import Icono from '../componentes/Icono.jsx'
import { useConsultaVigente } from '../consultaVigente.js'
import { useApp } from '../contexto.jsx'
import { fmtFecha } from '../util.js'
import { CADA_LISTA, useAviso } from '../vivo/useAviso.js'
import Estado from '../componentes/Estado.jsx'
import Tabla from '../componentes/Tabla.jsx'
import { useFiltrosUrl } from '../useFiltrosUrl.js'
import FiltrosPuestos from '../componentes/FiltrosPuestos.jsx'
import { FECHAS_REMISION, puestos, vaciosDe } from '../componentes/filtrosPuestos.js'
import { formatearEntero } from '../formato.js'

const COLUMNAS = [
  ['Número', 'numero'],
  ['Solicitud'],
  ['Proyecto'],
  ['Generada'],
  ['Conductor'],
  ['Recibida'],
  ['Estado', 'estado'],
]

// Historial de remisiones (#46): las remisiones nuevas (#40–#50), ya generadas. Cada fila abre su detalle, con el
// PDF, el Excel, las versiones y la recepción. Reemplaza el historial de la remisión del prototipo
const ESTADOS = [
  ['GENERADA', 'Generadas'],
  ['DESPACHADA', 'Despachadas'],
  ['PENDIENTE_ENTREGA', 'Pendientes de entrega'],
  ['RECIBIDA', 'Recibidas'],
  ['RECIBIDA_NOVEDADES', 'Recibidas con novedades'],
  ['ANULADA', 'Anuladas'],
]
// #171: también por cliente, por quién recibió y por la fecha de la firma de la recepción
const VACIO = {
  q: '',
  estado: '',
  proyecto: '',
  cliente: '',
  receptor: '',
  desde: '',
  hasta: '',
  recibida_desde: '',
  recibida_hasta: '',
  ...vaciosDe(FECHAS_REMISION), // llegan con las cifras del tablero (D32)
}

export default function Historial() {
  const { maestros } = useApp()
  const [f, setF] = useFiltrosUrl(VACIO)
  const [datos, setDatos] = useState({ results: [], count: 0, next: null })
  const [cargando, setCargando] = useState(true)
  const [verFiltros, setVerFiltros] = useState(false)
  const [error, setError] = useState('')
  const [receptores, setReceptores] = useState([])
  const consulta = useConsultaVigente()

  // Quiénes han recibido (#171): la misma lista del reporte consolidado, con el mismo permiso que este historial
  useEffect(() => {
    let vivo = true
    api
      .get('/reportes/personas/')
      .then((r) => vivo && setReceptores(r.receptores || []))
      .catch(() => null) // sin la lista, los demás filtros siguen sirviendo
    return () => {
      vivo = false
    }
  }, [])

  const parametros = useCallback(() => {
    const p = new URLSearchParams({ generadas: '1' })
    Object.entries(f).forEach(([k, v]) => v && p.set(k, v))
    return p.toString()
  }, [f])

  const cargar = useCallback(async () => {
    const turno = consulta.nueva()
    setCargando(true)
    setError('')
    try {
      const r = await api.get('/despachos/?' + parametros())
      if (consulta.vigente(turno)) setDatos(r.results ? r : { results: r, count: r.length, next: null })
    } catch (e) {
      if (consulta.vigente(turno)) setError(e.message)
    } finally {
      if (consulta.vigente(turno)) setCargando(false)
    }
  }, [parametros, consulta])

  useEffect(() => {
    const t = setTimeout(cargar, 250)
    return () => clearTimeout(t)
  }, [cargar])
  useAviso(['remision.'], () => cargar(), CADA_LISTA)

  async function mas() {
    if (!datos.next) return
    const turno = consulta.nueva()
    const r = await api.get('/despachos/' + new URL(datos.next).search)
    if (!consulta.vigente(turno)) return
    setDatos((d) => {
      const ya = new Set(d.results.map((x) => x.id))
      return { ...r, results: [...d.results, ...r.results.filter((x) => !ya.has(x.id))] }
    })
  }

  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })

  return (
    <div className="stack">
      <div className="cab-pagina">
        <h1>Historial de remisiones</h1>
        <p className="muted">
          Busca por número, solicitud, proyecto, cliente, conductor o quién la recibió. Abre una para ver sus
          documentos.
        </p>
      </div>
      <section className="card filtros">
        <label className="filtro-buscar">
          Buscar
          <input value={f.q} onChange={set('q')} placeholder="Número, solicitud, proyecto, cliente o quién recibió" />
        </label>
        <button
          type="button"
          className="btn btn-sec filtros-toggle"
          aria-expanded={verFiltros}
          onClick={() => setVerFiltros((v) => !v)}
        >
          {verFiltros ? 'Ocultar filtros' : 'Más filtros'}
        </button>
        <div className={'filtros-extra' + (verFiltros ? ' abierto' : '')}>
          <label>
            Estado
            <select value={f.estado} onChange={set('estado')}>
              <option value="">Todos</option>
              {ESTADOS.map(([v, t]) => (
                <option key={v} value={v}>
                  {t}
                </option>
              ))}
            </select>
          </label>
          <label>
            Proyecto
            <select value={f.proyecto} onChange={set('proyecto')}>
              <option value="">Todos</option>
              {maestros.proyectos.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.nombre}
                </option>
              ))}
            </select>
          </label>
          <label>
            Cliente
            <select value={f.cliente} onChange={set('cliente')}>
              <option value="">Todos</option>
              {(maestros.clientes || []).map((c) => (
                <option key={c.id} value={c.id}>
                  {c.nombre}
                </option>
              ))}
            </select>
          </label>
          <label>
            Recibió
            <select value={f.receptor} onChange={set('receptor')}>
              <option value="">Cualquiera</option>
              {receptores.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.nombre}
                </option>
              ))}
            </select>
          </label>
          <label>
            Generada desde
            <input type="date" value={f.desde} onChange={set('desde')} />
          </label>
          <label>
            Generada hasta
            <input type="date" value={f.hasta} onChange={set('hasta')} />
          </label>
          <label>
            Recibida desde
            <input type="date" value={f.recibida_desde} onChange={set('recibida_desde')} />
          </label>
          <label>
            Recibida hasta
            <input type="date" value={f.recibida_hasta} onChange={set('recibida_hasta')} />
          </label>
        </div>
        <FiltrosPuestos lista={puestos(f, FECHAS_REMISION)} onQuitar={(q) => setF({ ...f, ...q })} />
      </section>
      {datos.count > 0 && (
        <p className="muted">
          {formatearEntero(datos.count)} {datos.count === 1 ? 'remisión' : 'remisiones'}
        </p>
      )}
      {error && (
        <p className="msg-error" role="alert">
          <Icono n="alerta" size={18} />
          {error}
        </p>
      )}
      {!cargando && datos.results.length === 0 && !error && (
        <div className="vacio">
          <Icono n="lista" size={28} />
          <strong>No hay remisiones con esos filtros</strong>
          <span>Cambia o quita algún filtro para ver más resultados.</span>
        </div>
      )}
      {datos.results.length > 0 && (
        <Tabla etiqueta="Remisiones" columnas={COLUMNAS} ocupada={cargando}>
          {datos.results.map((r) => (
            <tr key={r.id}>
              <td>
                <Link to={`/despachos/${r.id}`}>{r.numero_texto}</Link>
              </td>
              <td>
                <span className="sin-corte">{r.solicitud_numero}</span>
              </td>
              <td>{r.proyecto_nombre}</td>
              <td>{fmtFecha(r.generada_en)}</td>
              <td>{r.conductor || '—'}</td>
              <td>
                {r.recibida_por_nombre ? (
                  <>
                    {r.recibida_por_nombre}
                    <br />
                    <small className="muted">{fmtFecha(r.recibida_el)}</small>
                  </>
                ) : (
                  '—'
                )}
              </td>
              <td>
                <Estado estado={r.estado} nombre={r.estado_nombre} />
              </td>
            </tr>
          ))}
        </Tabla>
      )}
      {datos.next && (
        <button className="btn btn-sec" onClick={mas}>
          Cargar más ({datos.count - datos.results.length} restantes)
        </button>
      )}
    </div>
  )
}
