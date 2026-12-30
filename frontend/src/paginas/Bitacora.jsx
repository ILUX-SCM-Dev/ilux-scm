import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api.js'
import { ListaCambios } from '../componentes/HistorialCambios.jsx'
import Icono from '../componentes/Icono.jsx'
import { useConsultaVigente } from '../consultaVigente.js'
import { fmtFecha } from '../util.js'
import { nombreDispositivo } from './dispositivo.js'
import { parametros } from './filtrosReporte.js'

// Bitácora con filtros (#166, §12, D19): quién hizo qué y cuándo, con IP y dispositivo. La ven Líder, Director y
// Administrador; la API vuelve a revisar el permiso y valida los filtros. Requiere conexión (la ruta va dentro de
// RequiereConexion) y consultarla no queda registrado.
const VACIO = { usuario: '', accion: '', modelo: '', q: '', desde: '', hasta: '' }
const ENLACES = {
  'solicitudes.Solicitud': (id) => `/solicitudes/${id}`,
  'remisiones.Remision': (id) => `/despachos/${id}`,
}

export default function Bitacora() {
  const [f, setF] = useState(VACIO)
  const [opciones, setOpciones] = useState({ acciones: [], modelos: [], personas: [] })
  const [datos, setDatos] = useState({ results: [], count: 0, next: null })
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')
  const [errores, setErrores] = useState({})
  const consulta = useConsultaVigente()

  useEffect(() => {
    api
      .get('/bitacora/opciones/')
      .then(setOpciones)
      .catch(() => {}) // sin opciones, las listas quedan en "Todas"; el texto y las fechas siguen sirviendo
  }, [])

  const cargar = useCallback(async () => {
    const turno = consulta.nueva()
    setCargando(true)
    setError('')
    setErrores({})
    try {
      const r = await api.get('/bitacora/' + parametros(f, []))
      if (consulta.vigente(turno)) setDatos(r)
    } catch (e) {
      if (!consulta.vigente(turno)) return
      setDatos({ results: [], count: 0, next: null })
      if (e.errores) setErrores(e.errores)
      else setError(e.message)
    } finally {
      if (consulta.vigente(turno)) setCargando(false)
    }
  }, [f, consulta])

  useEffect(() => {
    const t = setTimeout(cargar, 300)
    return () => clearTimeout(t)
  }, [cargar])

  async function mas() {
    if (!datos.next) return
    const turno = consulta.nueva()
    try {
      const r = await api.get('/bitacora/' + new URL(datos.next).search)
      if (!consulta.vigente(turno)) return
      setDatos((d) => {
        const ya = new Set(d.results.map((x) => x.id))
        return { ...r, results: [...d.results, ...r.results.filter((x) => !ya.has(x.id))] }
      })
    } catch (e) {
      if (consulta.vigente(turno)) setError(e.message)
    }
  }

  const set = (k) => (e) => setF((x) => ({ ...x, [k]: e.target.value }))
  const errorDe = (k) =>
    errores[k] && (
      <span className="msg-error" id={`bit-error-${k}`}>
        <Icono n="alerta" size={16} />
        {[].concat(errores[k]).join(' ')}
      </span>
    )
  const invalido = (k) => (errores[k] ? { 'aria-invalid': true, 'aria-describedby': `bit-error-${k}` } : {})
  const lista = (etiqueta, k, items, valor, nombre) => (
    <label>
      {etiqueta}
      <select value={f[k]} onChange={set(k)} {...invalido(k)}>
        <option value="">Todas</option>
        {items.map((o) => (
          <option key={valor(o)} value={valor(o)}>
            {nombre(o)}
          </option>
        ))}
      </select>
      {errorDe(k)}
    </label>
  )

  return (
    <div className="stack">
      <div className="cab-pagina">
        <h1>Bitácora</h1>
        <p className="muted">
          Todo lo que pasó en el sistema: quién lo hizo, cuándo, desde dónde y qué cambió. Nadie la puede modificar ni
          borrar. Deja un filtro vacío para no usarlo.
        </p>
      </div>
      <section className="card stack" aria-labelledby="bit-filtros">
        <h2 id="bit-filtros">Filtros</h2>
        <div className="grid2">
          {lista(
            'Persona',
            'usuario',
            opciones.personas,
            (p) => p.id,
            (p) => (p.activo ? p.nombre : `${p.nombre} (desactivado)`),
          )}
          {lista(
            'Acción',
            'accion',
            opciones.acciones,
            (a) => a.valor,
            (a) => a.nombre,
          )}
          {lista(
            'Tipo',
            'modelo',
            opciones.modelos,
            (m) => m.valor,
            (m) => m.nombre,
          )}
          <label>
            Buscar
            <input value={f.q} onChange={set('q')} placeholder="Número, nombre o motivo" {...invalido('q')} />
            {errorDe('q')}
          </label>
          <label>
            Desde
            <input type="date" value={f.desde} onChange={set('desde')} {...invalido('desde')} />
            {errorDe('desde')}
          </label>
          <label>
            Hasta
            <input type="date" value={f.hasta} onChange={set('hasta')} {...invalido('hasta')} />
            {errorDe('hasta')}
          </label>
        </div>
        <div className="fila-botones">
          <button type="button" className="btn btn-sec" onClick={() => setF(VACIO)}>
            Limpiar filtros
          </button>
        </div>
      </section>
      {error && (
        <p className="msg-error" role="alert">
          <Icono n="alerta" size={18} />
          {error}
        </p>
      )}
      {!cargando && datos.results.length === 0 && !error && (
        <div className="vacio">
          <Icono n="lista" size={28} />
          <strong>No hay registros con esos filtros</strong>
          <span>Cambia o quita algún filtro para ver más resultados.</span>
        </div>
      )}
      {datos.results.length > 0 && (
        <section className="card stack-sm" aria-labelledby="bit-registros" aria-busy={cargando}>
          <h2 id="bit-registros">
            {datos.count} {datos.count === 1 ? 'registro' : 'registros'}
          </h2>
          <ul className="historial bitacora">
            {datos.results.map((r) => (
              <Fila key={r.id} r={r} />
            ))}
          </ul>
        </section>
      )}
      {datos.next && (
        <button type="button" className="btn btn-sec" onClick={mas}>
          Cargar más ({datos.count - datos.results.length} restantes)
        </button>
      )}
    </div>
  )
}

function Fila({ r }) {
  const enlace = ENLACES[r.modelo]?.(r.objeto_id)
  const objeto = r.objeto_texto || r.objeto_id
  return (
    <li>
      <strong>{r.accion_nombre}</strong> · {r.usuario_nombre} · {fmtFecha(r.fecha)}
      {r.fecha_dispositivo && <small className="muted"> (en el celular: {fmtFecha(r.fecha_dispositivo)})</small>}
      <br />
      <span className="muted">{r.modelo_nombre}</span>
      {objeto && (enlace ? <Link to={enlace}> {objeto}</Link> : <span> {objeto}</span>)}
      {r.detalle && <span>: {r.detalle}</span>}
      <ListaCambios accion={r.accion} cambios={r.cambios} plegada />
      {(r.ip || r.dispositivo) && (
        <details className="muted bitacora-origen">
          <summary>{nombreDispositivo(r.dispositivo) || 'Desde dónde'}</summary>
          {[r.ip && `IP ${r.ip}`, r.dispositivo].filter(Boolean).join(' · ')}
        </details>
      )}
    </li>
  )
}
