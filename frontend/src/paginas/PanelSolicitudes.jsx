import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api.js'
import CamposFiltro from '../componentes/CamposFiltro.jsx'
import { FILTROS_VACIOS, hayFiltros, ponerFiltros } from '../componentes/filtrosSolicitudes.js'
import { useConsultaVigente } from '../consultaVigente.js'
import { useApp } from '../contexto.jsx'
import { formatearEntero } from '../formato.js'
import { fmtFecha } from '../util.js'
import { CADA_LISTA, useAviso } from '../vivo/useAviso.js'

// Grupos de estados del filtro. "Por atender" es lo que espera a la líder o al director; el resto se elige uno a uno.
// No hay "todas": la lista no lo muestra todo; una solicitud vieja se encuentra buscándola (#33, #170)
const FILTROS = [
  ['atender', 'Por atender', 'EN_REVISION,PENDIENTE_APROBACION_CLIENTE,PENDIENTE_AUTORIZACION'],
  ['EN_REVISION', 'En revisión', 'EN_REVISION'],
  ['PENDIENTE_APROBACION_CLIENTE', 'Pendientes de aprobación del cliente', 'PENDIENTE_APROBACION_CLIENTE'],
  ['PENDIENTE_AUTORIZACION', 'Pendientes de autorización', 'PENDIENTE_AUTORIZACION'],
  ['DEVUELTA', 'Devueltas para corrección', 'DEVUELTA'],
  ['AUTORIZADA', 'Autorizadas para almacén', 'AUTORIZADA'],
  ['EN_PROCESO_DESPACHO', 'En proceso de despacho', 'EN_PROCESO_DESPACHO'],
  ['REMISIONADA', 'Remisionadas', 'REMISIONADA'],
  ['CANCELADA', 'Canceladas', 'CANCELADA'],
]

// Panel de solicitudes (§6.6, #33) para la líder, el director y el administrador. Requiere conexión (D11).
// Las nuevas y los cambios de estado llegan en vivo (D22) y se marcan hasta que se recarga la pantalla.
export default function PanelSolicitudes() {
  const { avisar } = useApp()
  const nav = useNavigate()
  const [filtro, setFiltro] = useState('atender')
  const [cotizacion, setCotizacion] = useState('')
  const [f, setF] = useState(FILTROS_VACIOS) // #170: buscar, proyecto, cliente y fechas
  const [verFiltros, setVerFiltros] = useState(false)
  const [datos, setDatos] = useState(null)
  const [nuevas, setNuevas] = useState(() => new Set())
  const vistas = useRef(null) // ids que ya estaban al abrir: lo demás llegó en vivo
  const consulta = useConsultaVigente()

  const cargar = useCallback(async () => {
    // Buscando (número, proyecto, cliente o solicitante) se busca en todas, sin importar el estado elegido
    const p = ponerFiltros(new URLSearchParams(), f)
    if (!f.q.trim()) p.set('estado', FILTROS.find(([k]) => k === filtro)[2])
    if (cotizacion) p.set('cotizacion', cotizacion)
    const turno = consulta.nueva()
    try {
      const r = await api.get('/solicitudes/?' + p)
      if (!consulta.vigente(turno)) return // llegó tarde: ya se pidió otra cosa (AUD-18)
      setDatos(r)
      if (vistas.current === null) vistas.current = new Set(r.results.map((s) => s.id))
      else setNuevas(new Set(r.results.filter((s) => !vistas.current.has(s.id)).map((s) => s.id)))
    } catch (e) {
      if (consulta.vigente(turno)) avisar(e.message, 'error')
    }
  }, [filtro, cotizacion, f, avisar, consulta])

  useEffect(() => {
    const t = setTimeout(cargar, f.q ? 300 : 0)
    return () => clearTimeout(t)
  }, [cargar, f.q])
  useAviso(['solicitud.'], () => cargar(), CADA_LISTA)

  async function masResultados() {
    const turno = consulta.actual() // la página siguiente es de la consulta que se está viendo
    try {
      const r = await api.get(datos.next.replace(/^.*\/api/, ''))
      if (!consulta.vigente(turno)) return
      setDatos((d) => {
        const ya = new Set(d.results.map((s) => s.id)) // sin repetidas si algo cambió de página entre tanto
        return { ...r, results: [...d.results, ...r.results.filter((s) => !ya.has(s.id))] }
      })
    } catch (e) {
      if (consulta.vigente(turno)) avisar(e.message, 'error')
    }
  }

  const buscando = f.q.trim() !== ''
  return (
    <div className="stack">
      <div className="cab-pagina">
        <h1>Solicitudes</h1>
        <p className="muted">
          Las nuevas llegan solas. «Buscar» encuentra cualquier solicitud, en todos los estados, por su número,
          proyecto, cliente o solicitante.
        </p>
      </div>
      <section className="card filtros">
        <label className="filtro-buscar">
          Buscar
          <input
            type="search"
            value={f.q}
            onChange={(e) => setF({ ...f, q: e.target.value })}
            placeholder="Número, proyecto, cliente o solicitante"
          />
        </label>
        <label>
          Estado
          <select value={filtro} onChange={(e) => setFiltro(e.target.value)} disabled={buscando}>
            {FILTROS.map(([k, texto]) => (
              <option key={k} value={k}>
                {texto}
              </option>
            ))}
          </select>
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
            Cotización
            <select value={cotizacion} onChange={(e) => setCotizacion(e.target.value)}>
              <option value="">Con y sin cotización</option>
              <option value="1">Con cotización (aprobación del cliente)</option>
              <option value="0">Sin cotización</option>
            </select>
          </label>
          <CamposFiltro f={f} cambiar={setF} />
        </div>
      </section>

      {datos === null ? (
        <p className="muted">Cargando…</p>
      ) : datos.results.length === 0 ? (
        <p className="muted">
          {hayFiltros(f) ? 'No hay solicitudes con esos filtros.' : 'No hay solicitudes en este estado.'}
        </p>
      ) : (
        <div className="tabla-scroll" role="region" aria-label="Solicitudes" tabIndex={0}>
          <table className="tabla tabla-clic">
            <thead>
              <tr>
                <th>Número y fecha</th>
                <th>Proyecto y cliente</th>
                <th>Solicitante</th>
                <th>N.º de servicio</th>
                <th>Estado</th>
              </tr>
            </thead>
            <tbody>
              {datos.results.map((s) => (
                <tr
                  key={s.id}
                  className={nuevas.has(s.id) ? 'fila-nueva' : undefined}
                  onClick={() => nav(`/solicitudes/${s.id}`)}
                >
                  <td>
                    <Link to={`/solicitudes/${s.id}`} onClick={(e) => e.stopPropagation()}>
                      {s.numero_mostrado}
                    </Link>
                    {nuevas.has(s.id) && <span className="pill pill-amber"> Nueva</span>}
                    <br />
                    <small className="muted">{fmtFecha(s.creada_en)}</small>
                  </td>
                  <td>
                    {s.proyecto_nombre || '—'}
                    <br />
                    <small className="muted">{s.cliente_nombre}</small>
                  </td>
                  <td>{s.solicitante_nombre}</td>
                  <td className="campo-destacado">{s.numero_servicio ? formatearEntero(s.numero_servicio) : '—'}</td>
                  <td>
                    <span className={`pill ${s.estado === 'DEVUELTA' ? 'pill-bad' : 'pill-gray'}`}>
                      {s.estado_nombre}
                    </span>
                    {s.tipo_cotizacion && <span className="pill pill-amber"> Cotización</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {datos?.next && (
        <button type="button" className="btn btn-sec" onClick={masResultados}>
          Ver más
        </button>
      )}
    </div>
  )
}
