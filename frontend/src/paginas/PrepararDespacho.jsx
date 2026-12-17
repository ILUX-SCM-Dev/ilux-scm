import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api.js'
import Dialogo from '../componentes/Dialogo.jsx'
import Icono from '../componentes/Icono.jsx'
import { useConsultaVigente } from '../consultaVigente.js'
import { useApp } from '../contexto.jsx'
import { formatearDecimal } from '../formato.js'
import Elementos from '../solicitudes/Elementos.jsx'
import { etiquetaUnidad, fmtDia, fmtFecha } from '../util.js'
import { useAviso } from '../vivo/useAviso.js'

// De la API a las filas del componente Elementos (cantidades como número)
const aFilas = (elementos) =>
  elementos.map((e) => ({
    material: e.material,
    codigo: e.codigo,
    nombre: e.nombre,
    unidad: e.unidad,
    admite_decimales: e.admite_decimales,
    cantidad: Number(e.cantidad),
    observacion: e.observacion || '',
  }))

const aEnvio = (filas) =>
  filas.map((e) => ({ material: e.material, cantidad: String(e.cantidad), observacion: e.observacion || '' }))

const iguales = (a, b) => JSON.stringify(aEnvio(a)) === JSON.stringify(aEnvio(b))

// Preparar el despacho (§7.2, #40, D5): la copia de trabajo de almacén. Cambia cantidades, agrega y quita elementos
// sin justificar; la solicitud original no se toca (se ve al lado para comparar). Requiere conexión (D11).
// Guardar manda la versión que se cargó: si otra persona de almacén guardó antes, no se pisa su trabajo (AUD-15).
export default function PrepararDespacho() {
  const { id } = useParams()
  const nav = useNavigate()
  const { maestros, avisar, online } = useApp()
  const catalogo = maestros.catalogo || []
  const [d, setD] = useState(null)
  const [filas, setFilas] = useState([])
  const [error, setError] = useState('')
  const [guardando, setGuardando] = useState(false)
  const [conflicto, setConflicto] = useState(false)
  const [cambioAjeno, setCambioAjeno] = useState(false)
  const [descartando, setDescartando] = useState(false)
  const consulta = useConsultaVigente()
  const sucio = useRef(false)

  const cargar = useCallback(async () => {
    const turno = consulta.nueva()
    try {
      const r = await api.get(`/despachos/${id}/`)
      if (!consulta.vigente(turno)) return
      setD(r)
      setFilas(aFilas(r.elementos))
      setError('')
      setConflicto(false)
      setCambioAjeno(false)
    } catch (e) {
      if (consulta.vigente(turno)) setError(e.message)
    }
  }, [id, consulta])

  useEffect(() => {
    cargar()
  }, [cargar])

  sucio.current = d !== null && !iguales(filas, aFilas(d.elementos))

  // Otra pantalla de almacén cambió o descartó esta preparación: sin cambios propios se recarga; con cambios, se avisa
  useAviso(['remision.'], (m) => {
    if (m.tipo === 'reconexion' || String(m.id) === id) {
      if (sucio.current) setCambioAjeno(true)
      else cargar()
    }
  })

  async function guardar() {
    setGuardando(true)
    setError('')
    try {
      const r = await api.patch(`/despachos/${id}/`, { version: d.version, elementos: aEnvio(filas) })
      setD(r)
      setFilas(aFilas(r.elementos))
      setCambioAjeno(false)
      avisar('Preparación guardada', 'ok')
    } catch (e) {
      if (e.codigo === 'version' || e.codigo === 'estado') setConflicto(true)
      setError(e.message)
    } finally {
      setGuardando(false)
    }
  }

  async function descartar() {
    try {
      const r = await api.post(`/despachos/${id}/descartar/`, { version: d.version })
      avisar('Preparación descartada', 'ok')
      nav(`/solicitudes/${r.solicitud}`)
    } catch (e) {
      setDescartando(false)
      if (e.codigo === 'version' || e.codigo === 'estado') setConflicto(true)
      setError(e.message)
    }
  }

  if (error && !d) {
    return (
      <div className="stack">
        <p className="msg-error" role="alert">
          <Icono n="alerta" size={18} />
          {error}
        </p>
        <Link to="/bandeja">Volver a la bandeja</Link>
      </div>
    )
  }
  if (!d) return <p className="muted">Cargando…</p>

  const s = d.solicitud_datos
  const editable = d.acciones.includes('editar')
  return (
    <div className="stack">
      <div className="cab-pagina">
        <h1>Preparar despacho · {s.numero}</h1>
        <p className="muted">
          {s.proyecto_nombre}
          {s.cliente_nombre ? ` · ${s.cliente_nombre}` : ''} · Pidió {s.solicitante_nombre} · Requerida{' '}
          {fmtDia(s.fecha_requerida)}
        </p>
        <p className="muted">
          <span className="pill pill-gray">{d.estado_nombre}</span> Abierta por {d.creada_por_nombre} el{' '}
          {fmtFecha(d.creada_en)}
        </p>
      </div>

      {(conflicto || cambioAjeno) && (
        <div className="msg-error stack-sm" role="alert">
          <p>
            <Icono n="alerta" size={18} />
            Otra persona de almacén cambió esta preparación mientras la tenías abierta. Tus cambios siguen aquí, pero no
            se pueden guardar encima de los suyos.
          </p>
          <button type="button" className="btn btn-sec" onClick={cargar}>
            Ver la versión actual (descarta mis cambios)
          </button>
        </div>
      )}
      {error && !conflicto && (
        <p className="msg-error" role="alert">
          <Icono n="alerta" size={18} />
          {error}
        </p>
      )}
      {!online && <p className="ayuda">Sin conexión: preparar el despacho necesita señal.</p>}

      <section className="card stack-sm" aria-labelledby="pedido-titulo">
        <h2 id="pedido-titulo">Lo que pidió la solicitud</h2>
        <p className="ayuda">La solicitud original no cambia. «Falta» descuenta lo ya enviado en otras remisiones.</p>
        <div className="tabla-scroll" role="region" aria-label="Lo pedido en la solicitud" tabIndex={0}>
          <table className="tabla">
            <thead>
              <tr>
                <th>Código</th>
                <th>Elemento</th>
                <th>Unidad</th>
                <th className="num">Pedido</th>
                <th className="num">Falta</th>
              </tr>
            </thead>
            <tbody>
              {d.pedido.map((p) => (
                <tr key={p.material}>
                  <td>{p.codigo}</td>
                  <td>{p.nombre}</td>
                  <td>{etiquetaUnidad(p.unidad)}</td>
                  <td className="num">{formatearDecimal(Number(p.pedido))}</td>
                  <td className="num">{formatearDecimal(Number(p.pendiente))}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {s.observaciones && <p className="muted">Observaciones de la solicitud: {s.observaciones}</p>}
      </section>

      {editable ? (
        <Elementos
          form={{ elementos: filas }}
          cambiar={(c) => setFilas(c.elementos)}
          catalogo={catalogo}
          titulo="Lo que se va a enviar"
          nombreTabla="Elementos del despacho"
          vacio="No hay elementos. Agrega al menos uno antes de generar la remisión."
          escaner
        />
      ) : (
        <p className="muted">Esta preparación ya no se puede editar.</p>
      )}

      {editable && (
        <div className="fila-botones">
          <button type="button" className="btn btn-sec txt-bad" onClick={() => setDescartando(true)} disabled={!online}>
            Descartar preparación
          </button>
          <button
            type="button"
            className="btn btn-pri"
            onClick={guardar}
            disabled={!online || guardando || conflicto || cambioAjeno || !sucio.current}
          >
            {guardando ? 'Guardando…' : sucio.current ? 'Guardar cambios' : 'Guardado'}
          </button>
        </div>
      )}
      <p className="ayuda">Generar la remisión (número, QR y PDF) es el siguiente paso.</p>
      <Link to={`/solicitudes/${s.id}`}>Ver la solicitud</Link>

      {descartando && (
        <Dialogo titulo="Descartar la preparación" onCerrar={() => setDescartando(false)}>
          <div className="stack">
            <h2>Descartar la preparación</h2>
            <p>
              Se borra esta copia de trabajo (no tiene número). La solicitud {s.numero} sigue autorizada y se puede
              volver a preparar.
            </p>
            <div className="fila-botones">
              <button type="button" className="btn btn-sec" onClick={() => setDescartando(false)}>
                Volver
              </button>
              <button type="button" className="btn btn-bad" onClick={descartar}>
                Descartar
              </button>
            </div>
          </div>
        </Dialogo>
      )}
    </div>
  )
}
