import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api.js'
import CamposFiltro from '../componentes/CamposFiltro.jsx'
import EsperaPorTi from '../componentes/EsperaPorTi.jsx'
import { FILTROS_VACIOS, hayFiltros, ponerFiltros } from '../componentes/filtrosSolicitudes.js'
import { useConsultaVigente } from '../consultaVigente.js'
import { useApp } from '../contexto.jsx'
import { hoy } from '../formato.js'
import { fmtDia, fmtFecha } from '../util.js'
import { paginaSiguiente, useALaVista } from '../vivo/paginas.js'
import { CADA_LISTA, useAviso } from '../vivo/useAviso.js'
import Estado from '../componentes/Estado.jsx'
import Tabla from '../componentes/Tabla.jsx'
import { useFiltrosUrl } from '../useFiltrosUrl.js'

const COLUMNAS = [
  ['Número', 'numero'],
  ['Requerida'],
  ['Proyecto y cliente'],
  ['Solicitante'],
  ['Elementos', 'cantidad'],
  ['Autorizada por'],
  ['Estado', 'estado'],
]

// Qué se ve en la bandeja. Almacén solo recibe lo autorizado; lo ya remisionado queda en el historial (#39)
const FILTROS_BANDEJA = [
  ['todas', 'Por despachar y en despacho', 'AUTORIZADA,EN_PROCESO_DESPACHO'],
  ['AUTORIZADA', 'Autorizadas, sin empezar', 'AUTORIZADA'],
  ['EN_PROCESO_DESPACHO', 'En proceso de despacho', 'EN_PROCESO_DESPACHO'],
]

// #170: buscar y proyecto, dentro de lo que muestra la bandeja. Viven en la dirección (AUD-105)
const VACIO = { ...FILTROS_VACIOS, estado: 'todas' }
const grupo = (clave) => FILTROS_BANDEJA.find(([k]) => k === clave) || FILTROS_BANDEJA[0]

const TIPO_FIRMA = { LIDER: 'Líder', DIRECTOR: 'Director' }

// Para hoy, vencida o con tiempo, según la fecha requerida (día de Colombia)
function urgencia(fecha) {
  if (!fecha) return null
  const h = hoy()
  if (fecha < h) return ['Vencida', 'pill-bad']
  if (fecha === h) return ['Para hoy', 'pill-amber']
  return null
}

// Bandeja de almacén (§7.1, #39): las solicitudes autorizadas, la que se necesita antes primero. Requiere conexión
// (D11). Las que se autorizan mientras está abierta llegan solas (D22) y se marcan como nuevas.
export default function BandejaAlmacen() {
  const { avisar } = useApp()
  const nav = useNavigate()
  const [f, setF] = useFiltrosUrl(VACIO)
  const [datos, setDatos] = useState(null)
  const [nuevas, setNuevas] = useState(() => new Set())
  const vistas = useRef(null) // ids que ya estaban al abrir: lo demás llegó en vivo
  const consulta = useConsultaVigente()
  const vista = useALaVista(datos?.results)

  // `enVivo`: llegó un aviso; se vuelve a pedir todo lo que ya estaba a la vista (AUD-139)
  const cargar = useCallback(
    async (enVivo = false) => {
      const { estado, ...resto } = f
      const p = ponerFiltros(new URLSearchParams({ estado: grupo(estado)[2], orden: 'requerida' }), resto)
      const turno = consulta.nueva()
      try {
        const r = await (enVivo ? vista.refrescar('/solicitudes/?' + p) : api.get('/solicitudes/?' + p))
        if (!consulta.vigente(turno)) return // llegó tarde: ya se pidió otra cosa (AUD-18)
        setDatos(r)
        if (vistas.current === null) vistas.current = new Set(r.results.map((s) => s.id))
        else setNuevas(new Set(r.results.filter((s) => !vistas.current.has(s.id)).map((s) => s.id)))
      } catch (e) {
        if (consulta.vigente(turno)) avisar(e.message, 'error')
      }
    },
    [f, avisar, consulta, vista],
  )

  useEffect(() => {
    const t = setTimeout(() => cargar(), f.q ? 300 : 0)
    return () => clearTimeout(t)
  }, [cargar, f.q])
  // solicitud.autorizada trae las nuevas; solicitud.cambio, las canceladas o las que pasan a despacho
  useAviso(['solicitud.', 'remision.'], () => cargar(true), CADA_LISTA)

  async function masResultados() {
    vista.pideMas()
    const turno = consulta.actual()
    try {
      const r = await paginaSiguiente(datos.next)
      if (!consulta.vigente(turno)) return
      r.results.forEach((s) => vistas.current.add(s.id)) // ya estaban: solo es «Nueva» la que llega en vivo
      setDatos((d) => vista.sumar(d, r))
    } catch (e) {
      if (consulta.vigente(turno)) avisar(e.message, 'error')
    }
  }

  return (
    <div className="stack">
      <div className="cab-pagina">
        <h1>Bandeja de almacén</h1>
        <p className="muted">Solicitudes autorizadas, la que se necesita antes primero. Las nuevas llegan solas.</p>
      </div>
      <EsperaPorTi />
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
          Mostrar
          <select value={grupo(f.estado)[0]} onChange={(e) => setF({ ...f, estado: e.target.value })}>
            {FILTROS_BANDEJA.map(([k, texto]) => (
              <option key={k} value={k}>
                {texto}
              </option>
            ))}
          </select>
        </label>
        <CamposFiltro f={f} cambiar={setF} conCliente={false} conFechas={false} />
      </section>

      {datos === null ? (
        <p className="muted">Cargando…</p>
      ) : datos.results.length === 0 ? (
        <p className="muted">
          {hayFiltros({ ...f, estado: '' })
            ? 'No hay solicitudes por despachar con esos filtros.'
            : 'No hay solicitudes por despachar.'}
        </p>
      ) : (
        <Tabla etiqueta="Bandeja de almacén" columnas={COLUMNAS} className="tabla-clic">
          {datos.results.map((s) => {
            const u = urgencia(s.fecha_requerida)
            const firma = s.firmas?.at(-1)
            return (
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
                  <small className="muted">Enviada {fmtFecha(s.enviada_en)}</small>
                </td>
                <td>
                  {fmtDia(s.fecha_requerida)}
                  {u && <span className={`pill ${u[1]}`}> {u[0]}</span>}
                </td>
                <td>
                  {s.proyecto_nombre || '—'}
                  <br />
                  <small className="muted">{s.cliente_nombre}</small>
                </td>
                <td>{s.solicitante_nombre}</td>
                <td>{s.total_elementos ?? '—'}</td>
                <td>
                  {firma ? (
                    <>
                      {firma.usuario_nombre}
                      <br />
                      <small className="muted">
                        {TIPO_FIRMA[firma.tipo] || firma.tipo} · {fmtFecha(firma.fecha)}
                      </small>
                    </>
                  ) : (
                    '—'
                  )}
                </td>
                <td>
                  <Estado estado={s.estado} nombre={s.estado_nombre} />
                  {s.preparacion && (
                    <>
                      <br />
                      <small className="muted">Preparando: {s.preparacion.por}</small>
                    </>
                  )}
                </td>
              </tr>
            )
          })}
        </Tabla>
      )}
      {datos?.next && (
        <button type="button" className="btn btn-sec" onClick={masResultados}>
          Ver más
        </button>
      )}
    </div>
  )
}
