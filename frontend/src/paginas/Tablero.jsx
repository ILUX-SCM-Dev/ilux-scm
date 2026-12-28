import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api.js'
import CamposFiltro from '../componentes/CamposFiltro.jsx'
import Estado from '../componentes/Estado.jsx'
import Icono from '../componentes/Icono.jsx'
import Tabla from '../componentes/Tabla.jsx'
import { useConsultaVigente } from '../consultaVigente.js'
import { formatearDecimal, formatearEntero } from '../formato.js'
import Semanas from '../tablero/Semanas.jsx'
import { CIFRAS_PERIODO, CORTO, duracion, enlaceDe } from '../tablero/textos.js'
import { useFiltrosUrl } from '../useFiltrosUrl.js'
import { fmtDia, fmtFecha } from '../util.js'
import { CADA_LISTA, useAviso } from '../vivo/useAviso.js'

const VACIO = { periodo: 'mes', desde: '', hasta: '', proyecto: '', cliente: '' }
const PERIODOS = [
  ['semana', 'Esta semana'],
  ['mes', 'Este mes'],
  ['fechas', 'Entre fechas'],
]
const COLUMNAS = [['Número', 'numero'], ['Proyecto'], ['Sin moverse', 'cantidad'], ['Estado', 'estado']]
const dias = (n) => `${formatearEntero(n)} ${n === 1 ? 'día' : 'días'}`

// Tablero de la directora (D32): cómo van las solicitudes y las remisiones, sin abrir listas una por una. Es de
// consulta: se firma en la solicitud. Cada cifra abre la lista con su mismo filtro, que manda la API. Requiere conexión.
export default function Tablero() {
  const [f, setF] = useFiltrosUrl(VACIO)
  const [t, setT] = useState(null)
  const [error, setError] = useState('')
  const consulta = useConsultaVigente()
  const faltanFechas = f.periodo === 'fechas' && !(f.desde && f.hasta)

  const cargar = useCallback(async () => {
    if (faltanFechas) return // se sigue viendo lo anterior mientras elige las dos
    const { desde, hasta, ...resto } = f
    const p = new URLSearchParams(Object.entries(resto).filter(([, v]) => v))
    if (f.periodo === 'fechas') {
      p.set('desde', desde)
      p.set('hasta', hasta)
    }
    const turno = consulta.nueva()
    try {
      const r = await api.get('/tablero/?' + p)
      if (!consulta.vigente(turno)) return
      setT(r)
      setError('')
    } catch (e) {
      if (consulta.vigente(turno)) setError(e.message)
    }
  }, [f, faltanFechas, consulta])

  useEffect(() => {
    cargar()
  }, [cargar])
  useAviso(['solicitud.', 'remision.'], () => cargar(), CADA_LISTA)

  return (
    <div className="stack tablero">
      <div className="cab-pagina">
        <h1>Tablero</h1>
        <p className="muted">Cómo van las solicitudes y las remisiones. Se actualiza solo.</p>
      </div>
      <section className="filtros" aria-label="Filtros de todo el tablero">
        <CamposFiltro f={f} cambiar={setF} conFechas={false} />
      </section>
      {error && (
        <p className="msg-error" role="alert">
          <Icono n="alerta" size={18} />
          {error}
        </p>
      )}
      {!t ? (
        !error && <p className="muted">Cargando…</p>
      ) : (
        <>
          <Ahora t={t} />
          <Atascos a={t.atascos} />
          <Novedades lista={t.novedades} />
          <section className="card stack" aria-labelledby="periodo-titulo">
            <div>
              <h2 id="periodo-titulo">En el periodo</h2>
              <p className="ayuda">Estas fechas solo cambian esta sección. Lo de arriba es lo que pasa ahora.</p>
            </div>
            <Periodo f={f} setF={setF} />
            {faltanFechas ? (
              <p className="ayuda" role="status">
                Elige las dos fechas.
              </p>
            ) : (
              <EnElPeriodo p={t.periodo} />
            )}
          </section>
        </>
      )}
    </div>
  )
}

function Cifra({ x, children, resalta }) {
  return (
    <Link to={enlaceDe(x)} className={'cifra' + (resalta && x.valor > 0 ? ' cifra-hay' : '')}>
      <strong>{formatearEntero(x.valor)}</strong> {children}
    </Link>
  )
}

// Lo que necesita atención y cuánto hay en cada paso: en computador se ve sin desplazarse
function Ahora({ t }) {
  const { firma, vence } = t.atencion
  return (
    <>
      <section className="stack-sm" aria-labelledby="atencion-titulo">
        <h2 id="atencion-titulo">Lo que necesita atención</h2>
        <div className="cifras">
          <Cifra x={firma} resalta>
            <span>
              {firma.valor === 0
                ? 'No hay nada esperando tu firma'
                : firma.valor === 1
                  ? 'Solicitud espera tu firma'
                  : 'Solicitudes esperan tu firma'}
            </span>
          </Cifra>
          <Cifra x={vence} resalta>
            <span>
              {vence.valor === 0
                ? `Nada pendiente para los próximos ${vence.dias} días`
                : `Se ${vence.valor === 1 ? 'necesita' : 'necesitan'} en ${vence.dias} días o ya se pasó la fecha`}
            </span>
          </Cifra>
        </div>
      </section>
      {[
        ['Solicitudes ahora', t.solicitudes],
        ['Remisiones ahora', t.remisiones],
      ].map(([titulo, filas]) => (
        <section key={titulo} className="stack-sm" aria-label={titulo}>
          <h2>{titulo}</h2>
          <div className="cifras cifras-estado">
            {filas.map((x) => (
              <Cifra key={x.estado} x={x}>
                <Estado estado={x.estado} nombre={CORTO[x.estado] || x.estado_nombre} />
              </Cifra>
            ))}
          </div>
        </section>
      ))}
    </>
  )
}

function Atascos({ a }) {
  return (
    <section className="stack-sm" aria-labelledby="atascos-titulo">
      <div>
        <h2 id="atascos-titulo">Lo que lleva más tiempo quieto</h2>
        <p className="ayuda">
          Sin cambiar de estado desde hace {a.dias} días o más.
          {a.total > a.filas.length && ` Son ${formatearEntero(a.total)}; aquí van las ${a.filas.length} más antiguas.`}
        </p>
      </div>
      {a.filas.length === 0 ? (
        <p className="card muted">Nada está atascado.</p>
      ) : (
        <Tabla etiqueta="Lo que lleva más tiempo quieto" columnas={COLUMNAS}>
          {a.filas.map((x) => (
            <tr key={x.id}>
              <td>
                {x.tipo === 'solicitud' ? (
                  <Link to={`/solicitudes/${x.id}`}>{x.numero}</Link>
                ) : (
                  <Link to={`/despachos/${x.id}`}>Remisión {x.numero}</Link>
                )}
              </td>
              <td>{x.proyecto || '—'}</td>
              <td>{dias(x.dias)}</td>
              <td>
                <Estado estado={x.estado} nombre={x.estado_nombre} />
              </td>
            </tr>
          ))}
        </Tabla>
      )}
    </section>
  )
}

function Novedades({ lista }) {
  return (
    <section className="card stack-sm" aria-labelledby="novedades-titulo">
      <h2 id="novedades-titulo">Lo último que llegó mal</h2>
      {lista.length === 0 ? (
        <p className="muted">Ninguna recepción ha tenido novedades.</p>
      ) : (
        <ul className="novedades">
          {lista.map((r) => (
            <li key={r.remision}>
              <p>
                <Link to={`/despachos/${r.remision}`}>Remisión {r.numero}</Link> · {r.proyecto}
                <br />
                <small className="muted">
                  La recibió {r.recibio} el {fmtFecha(r.fecha)}
                </small>
              </p>
              {r.elementos.map((e, i) => (
                <p key={i}>
                  <strong>{e.nombre}:</strong> {e.novedad} (llegó {formatearDecimal(Number(e.recibido))} de{' '}
                  {formatearDecimal(Number(e.enviado))})
                </p>
              ))}
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

function Periodo({ f, setF }) {
  const fecha = (k) => (e) => setF({ ...f, [k]: e.target.value })
  return (
    <div className="filtros" role="group" aria-label="Periodo">
      <div className="opciones">
        {PERIODOS.map(([k, texto]) => (
          <button
            key={k}
            type="button"
            className={'btn ' + (f.periodo === k ? 'btn-negro' : 'btn-sec')}
            aria-pressed={f.periodo === k}
            onClick={() => setF({ ...f, periodo: k, ...(k === 'fechas' ? {} : { desde: '', hasta: '' }) })}
          >
            {texto}
          </button>
        ))}
      </div>
      {f.periodo === 'fechas' && (
        <>
          <label>
            Desde
            <input type="date" value={f.desde} max={f.hasta || undefined} onChange={fecha('desde')} />
          </label>
          <label>
            Hasta
            <input type="date" value={f.hasta} min={f.desde || undefined} onChange={fecha('hasta')} />
          </label>
        </>
      )}
    </div>
  )
}

function EnElPeriodo({ p }) {
  const { enviada_a_autorizada: autorizar, despachada_a_recibida: recibir } = p.tiempos
  return (
    <>
      <p>
        <strong>
          Del {fmtDia(p.desde)} al {fmtDia(p.hasta)}
        </strong>
      </p>
      {CIFRAS_PERIODO.map(([titulo, filas]) => (
        <div key={titulo} className="stack-sm">
          <h3>{titulo}</h3>
          <div className="cifras cifras-chicas">
            {filas.map(([clave, texto]) => (
              <Cifra key={clave} x={p[clave]}>
                <span>{texto}</span>
              </Cifra>
            ))}
          </div>
        </div>
      ))}
      <div className="stack-sm">
        <h3>Tiempo típico</h3>
        <dl className="tiempos">
          <Tiempo nombre="De enviada a autorizada" x={autorizar} uno="solicitud" varias="solicitudes" />
          <Tiempo nombre="De despachada a recibida" x={recibir} uno="remisión" varias="remisiones" />
        </dl>
        <p className="ayuda">La mitad tardó menos que esto y la otra mitad, más.</p>
      </div>
      <Semanas semanas={p.semanas} />
    </>
  )
}

function Tiempo({ nombre, x, uno, varias }) {
  const n = x.calculado_con
  return (
    <div>
      <dt>{nombre}</dt>
      <dd>
        {n === 0 ? (
          `Todavía no hay ${varias} para calcularlo`
        ) : (
          <>
            <strong>{duracion(x.segundos)}</strong>{' '}
            <small className="muted">
              con {formatearEntero(n)} {n === 1 ? uno : varias}
            </small>
          </>
        )}
      </dd>
    </div>
  )
}
