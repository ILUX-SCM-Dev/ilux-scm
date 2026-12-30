import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api.js'
import CamposFiltro from '../componentes/CamposFiltro.jsx'
import { FILTROS_VACIOS, hayFiltros, ponerFiltros } from '../componentes/filtrosSolicitudes.js'
import { useConsultaVigente } from '../consultaVigente.js'
import { useApp } from '../contexto.jsx'
import { formatearEntero } from '../formato.js'
import { fmtFecha } from '../util.js'
import { paginaSiguiente, useALaVista } from '../vivo/paginas.js'
import { CADA_LISTA, useAviso } from '../vivo/useAviso.js'
import Estado from '../componentes/Estado.jsx'
import Tabla from '../componentes/Tabla.jsx'
import { useFiltrosUrl } from '../useFiltrosUrl.js'
import FiltrosPuestos from '../componentes/FiltrosPuestos.jsx'
import { FECHAS_SOLICITUD, puestos, vaciosDe } from '../componentes/filtrosPuestos.js'

const COLUMNAS = [
  ['Número y fecha', 'numero'],
  ['Proyecto y cliente'],
  ['Solicitante'],
  ['N.º de servicio'],
  ['Estado', 'estado'],
]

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

// #170; viven en la dirección (AUD-105). Los de fecha y `vence` llegan con las cifras del tablero (D32)
const VACIO = { ...FILTROS_VACIOS, cotizacion: '', estado: 'atender', vence: '', ...vaciosDe(FECHAS_SOLICITUD) }
// Con uno de esos filtros la lista ya está acotada y puede mostrar todos los estados; sin ellos, no (#33)
const TODAS = ['todas', 'Todos los estados', '']
const opciones = (f) => (puestos(f, FECHAS_SOLICITUD).length ? [TODAS, ...FILTROS] : FILTROS)
const grupo = (f) => opciones(f).find(([k]) => k === f.estado) || FILTROS[0]

// Panel de solicitudes (§6.6, #33) para la líder, el director y el administrador. Requiere conexión (D11).
// Las nuevas y los cambios de estado llegan en vivo (D22) y se marcan hasta que se recarga la pantalla.
export default function PanelSolicitudes() {
  const { avisar } = useApp()
  const nav = useNavigate()
  const [f, setF] = useFiltrosUrl(VACIO)
  const [verFiltros, setVerFiltros] = useState(false)
  const [datos, setDatos] = useState(null)
  const [nuevas, setNuevas] = useState(() => new Set())
  const vistas = useRef(null) // ids que ya estaban al abrir: lo demás llegó en vivo
  const consulta = useConsultaVigente()
  const vista = useALaVista(datos?.results)

  // `enVivo`: llegó un aviso; se vuelve a pedir todo lo que ya estaba a la vista (AUD-139)
  const cargar = useCallback(
    async (enVivo = false) => {
      // Buscando (número, proyecto, cliente o solicitante) se busca en todas, sin importar el estado elegido
      const { estado: _, ...resto } = f
      const p = ponerFiltros(new URLSearchParams(), resto)
      const estados = grupo(f)[2]
      if (!f.q.trim() && estados) p.set('estado', estados)
      if (f.vence) p.set('orden', 'requerida')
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
  useAviso(['solicitud.'], () => cargar(true), CADA_LISTA)

  async function masResultados() {
    vista.pideMas()
    const turno = consulta.actual() // la página siguiente es de la consulta que se está viendo
    try {
      const r = await paginaSiguiente(datos.next)
      if (!consulta.vigente(turno)) return
      r.results.forEach((s) => vistas.current.add(s.id)) // ya estaban: solo es «Nueva» la que llega en vivo
      setDatos((d) => vista.sumar(d, r))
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
          <select value={grupo(f)[0]} onChange={(e) => setF({ ...f, estado: e.target.value })} disabled={buscando}>
            {opciones(f).map(([k, texto]) => (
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
            <select value={f.cotizacion} onChange={(e) => setF({ ...f, cotizacion: e.target.value })}>
              <option value="">Con o sin</option>
              <option value="1">Con cotización (aprobación del cliente)</option>
              <option value="0">Sin cotización</option>
            </select>
          </label>
          <CamposFiltro f={f} cambiar={setF} conArchivados />
        </div>
        <FiltrosPuestos lista={puestos(f, FECHAS_SOLICITUD)} onQuitar={(q) => setF({ ...f, ...q })} />
      </section>

      {datos?.count > 0 && (
        <p className="muted">
          {formatearEntero(datos.count)} {datos.count === 1 ? 'solicitud' : 'solicitudes'}
        </p>
      )}
      {datos === null ? (
        <p className="muted">Cargando…</p>
      ) : datos.results.length === 0 ? (
        <p className="muted">
          {hayFiltros({ ...f, estado: '' })
            ? 'No hay solicitudes con esos filtros.'
            : 'No hay solicitudes en este estado.'}
        </p>
      ) : (
        <Tabla etiqueta="Solicitudes" columnas={COLUMNAS} className="tabla-clic">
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
                <Estado estado={s.estado} nombre={s.estado_nombre} />
                {s.tipo_cotizacion && <span className="pill pill-amber"> Cotización</span>}
              </td>
            </tr>
          ))}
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
