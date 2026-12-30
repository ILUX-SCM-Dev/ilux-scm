import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api.js'
import { TextoSugerencias } from '../componentes/campos/index.js'
import AvisoAMedias from '../componentes/AvisoAMedias.jsx'
import Dialogo from '../componentes/Dialogo.jsx'
import HistorialCambios from '../componentes/HistorialCambios.jsx'
import Icono from '../componentes/Icono.jsx'
import { useConsultaVigente } from '../consultaVigente.js'
import { useApp } from '../contexto.jsx'
import { formatearDecimal } from '../formato.js'
import Elementos from '../solicitudes/Elementos.jsx'
import { useAMedias } from '../sinconexion/useAMedias.js'
import { etiquetaUnidad, fmtDia, fmtFecha } from '../util.js'
import { useAviso } from '../vivo/useAviso.js'
import { useBase } from '../vivo/useBase.js'
import { aEnvio, aFilas, iguales } from '../despacho/filas.js'
import AccionesRemision from '../despacho/AccionesRemision.jsx'
import { SinEnviar } from '../despacho/DespachosDeSolicitud.jsx'
import Estado from '../componentes/Estado.jsx'
import Tabla from '../componentes/Tabla.jsx'
import QueSigue from '../componentes/QueSigue.jsx'
import { sigueRemision } from '../queSigue.js'

const COLUMNAS_ENVIADO = [
  ['Código', 'corto'],
  ['Elemento', 'nombre'],
  ['Unidad', 'corto'],
  ['Enviado', 'cantidad'],
  ['Queda pendiente', 'cantidad'],
]

const COLUMNAS_PEDIDO = [
  ['Código', 'corto'],
  ['Elemento', 'nombre'],
  ['Unidad', 'corto'],
  ['Pedido', 'cantidad'],
  ['Falta', 'cantidad'],
]

// Preparar el despacho (§7.2, #40, D5): la copia de trabajo de almacén. Cambia cantidades, agrega y quita elementos
// sin justificar; la solicitud original no se toca (se ve al lado para comparar). Requiere conexión (D11).
// Guardar manda la versión que se cargó: si otra persona de almacén guardó antes, no se pisa su trabajo (AUD-15).
// AUD-35: cada diálogo (generar, descartar) y el despacho confirman con la versión que se vio al abrirlos.
// AUD-39: una respuesta que llega tarde nunca reemplaza lo que la persona escribió mientras tanto.
export default function PrepararDespacho() {
  const { id } = useParams()
  const nav = useNavigate()
  const { maestros, avisar, online, puede } = useApp()
  const catalogo = maestros.catalogo || []
  const [d, setD] = useState(null)
  const [filas, setFilas] = useState([])
  const [error, setError] = useState('')
  const [guardando, setGuardando] = useState(false)
  const [conflicto, setConflicto] = useState(false)
  const [cambioAjeno, setCambioAjeno] = useState(false)
  const [descartando, setDescartando] = useState(false)
  const [generando, setGenerando] = useState(false)
  const [propias, setPropias] = useState(0)
  const consulta = useConsultaVigente()
  const sucio = useRef(false)
  // AUD-127: un elemento que se eligió y no se agregó, o una fila que se está cambiando
  const elementos = useRef(null)
  const [aMedias, setAMedias] = useState('')
  const hayAMedias = useRef(false)
  const [vez, setVez] = useState(0) // al descartar los cambios propios, la lista empieza de cero
  const dActual = useRef(null)
  // AUD-129: lo cambiado y sin guardar queda en el celular, con la preparación sobre la que se cambió
  const copia = useAMedias(`preparar_${id}`)
  const [retomado, setRetomado] = useState(false)
  // AUD-39: cada cambio de la persona sube esta revisión. Una respuesta pedida con otra revisión llega tarde
  const revision = useRef(0)
  const editar = (nuevas) => {
    revision.current += 1
    setFilas(nuevas)
  }

  // Solo hacia adelante: una respuesta con una versión menor que la que ya se muestra es vieja y se ignora
  const mostrar = useCallback((r, conFilas = true) => {
    const ya = dActual.current
    if (ya && ya.id === r.id && r.version < ya.version) return false
    dActual.current = r
    setD(r)
    if (conFilas) setFilas(aFilas(r.elementos))
    return true
  }, [])

  const cargar = useCallback(
    async ({ forzar = false } = {}) => {
      const turno = consulta.nueva()
      const rev = revision.current
      try {
        const r = await api.get(`/despachos/${id}/`)
        if (!consulta.vigente(turno)) return
        const ya = dActual.current
        const mia = !ya && !forzar && r.acciones.includes('editar') ? copia.valor : null
        if (mia) {
          // Si otra persona la cambió mientras tanto, se sigue sobre la que se tenía y se avisa como siempre (AUD-15)
          const otra = r.version > mia.d.version
          mostrar(otra ? mia.d : r, false)
          setFilas(mia.filas)
          setRetomado(true)
          setCambioAjeno(otra)
          setError('')
          return
        }
        // Con cambios sin guardar no se le borra nada a la persona; si hay versión nueva, se avisa
        if (!forzar && ya && (sucio.current || hayAMedias.current || revision.current !== rev)) {
          if (r.version > ya.version) setCambioAjeno(true)
          return
        }
        if (forzar) {
          dActual.current = null
          setRetomado(false)
          setVez((n) => n + 1)
        }
        if (!mostrar(r)) return
        setError('')
        setConflicto(false)
        setCambioAjeno(false)
      } catch (e) {
        if (!consulta.vigente(turno)) return
        if (forzar || !sucio.current) setError(e.message)
        else if (e.status === 404) setCambioAjeno(true) // la descartaron mientras se editaba
      }
    },
    [id, consulta, mostrar, copia],
  )

  useEffect(() => {
    if (copia) cargar() // primero se mira si había cambios sin guardar
  }, [cargar, copia])

  sucio.current = d !== null && !iguales(filas, aFilas(d.elementos))
  useEffect(() => {
    if (!d || !copia || d.id !== id) return
    if (d.acciones.includes('editar') && sucio.current) copia.guardar({ d, filas })
    else copia.borrar()
  }, [d, filas, copia, id])
  hayAMedias.current = Boolean(aMedias)

  // Esta preparación cambió. El aviso no dice quién fue (D22) y puede ser el de lo que esta misma persona acaba de
  // guardar: se compara la versión antes de decir que fue otra (AUD-84)
  useAviso(['remision.'], (m) => {
    if (copia && (m.tipo === 'reconexion' || String(m.id) === id)) cargar()
  })

  // Respuesta de una acción propia: vale más que cualquier consulta en curso (que se pidió antes)
  function hecho(r, conFilas = true) {
    consulta.nueva()
    setPropias((n) => n + 1) // lo que cambió fue obra de esta persona: el despacho parte de la versión nueva
    mostrar(r, conFilas)
  }

  async function guardar() {
    if (elementos.current?.revisar()) return setError('')
    setGuardando(true)
    setError('')
    const rev = revision.current
    try {
      const r = await api.patch(`/despachos/${id}/`, { version: d.version, elementos: aEnvio(filas) })
      // AUD-39: si siguió editando mientras se guardaba, lo nuevo se queda (sobre la versión recién guardada)
      hecho(r, revision.current === rev)
      setCambioAjeno(false)
      setRetomado(false)
      avisar('Preparación guardada', 'ok')
    } catch (e) {
      if (e.codigo === 'version' || e.codigo === 'estado') setConflicto(true)
      setError(e.message)
    } finally {
      setGuardando(false)
    }
  }

  async function descartar(base) {
    try {
      const r = await api.post(`/despachos/${id}/descartar/`, { version: base.version })
      await copia.borrar()
      avisar('Preparación descartada', 'ok')
      nav(`/solicitudes/${r.solicitud}`)
    } catch (e) {
      setDescartando(false)
      if (e.codigo === 'version' || e.codigo === 'estado' || e.status === 404) setConflicto(true)
      setError(e.message)
    }
  }

  async function generar(base, esUltima) {
    try {
      const r = await api.post(`/despachos/${id}/generar/`, { version: base.version, es_ultima: esUltima })
      setGenerando(false)
      hecho(r)
      avisar(`Remisión ${r.numero_texto} generada. Falta despacharla para que la puedan recibir.`, 'ok')
    } catch (e) {
      setGenerando(false)
      if (e.codigo === 'version' || e.codigo === 'estado' || e.status === 404) setConflicto(true)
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
    <div className="stack letra-16">
      <div className="cab-pagina">
        <h1>{d.numero_texto ? `Remisión N.º ${d.numero_texto}` : `Preparar despacho · ${s.numero}`}</h1>
        <p className="muted">
          {s.proyecto_nombre}
          {s.cliente_nombre ? ` · ${s.cliente_nombre}` : ''} · Pidió {s.solicitante_nombre} · Requerida{' '}
          {fmtDia(s.fecha_requerida)}
        </p>
        <div className="fila-izq">
          <Estado estado={d.estado} nombre={d.estado_nombre} />
          {d.es_ultima && <span className="pill pill-amber">Última de la solicitud</span>}
        </div>
        <p className="muted">
          Abierta por {d.creada_por_nombre} el {fmtFecha(d.creada_en)}
          {d.generada_en && ` · generada por ${d.generada_por_nombre} el ${fmtFecha(d.generada_en)}`}
          {d.numero_texto && (
            <>
              {' · solicitud '}
              <span className="sin-corte">{s.numero}</span>
            </>
          )}
        </p>
      </div>

      <QueSigue sigue={sigueRemision(d, { recibe: puede('remision.recibir') })} />

      {(conflicto || cambioAjeno) && (
        <div className="msg-error stack-sm" role="alert">
          <p>
            <Icono n="alerta" size={18} />
            Otra persona de almacén cambió esta preparación mientras la tenías abierta. Tus cambios siguen aquí, pero no
            se pueden guardar encima de los suyos.
          </p>
          <button type="button" className="btn btn-sec" onClick={() => cargar({ forzar: true })}>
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
      {retomado && !conflicto && !cambioAjeno && (
        <AvisoAMedias
          onSeguir={() => setRetomado(false)}
          onEmpezar={() => {
            setRetomado(false)
            setVez((n) => n + 1)
            editar(aFilas(d.elementos))
          }}
        />
      )}
      {!online && <p className="ayuda">Sin conexión: preparar el despacho necesita señal.</p>}

      {/* AUD-114: lo que falta va de primero; al final de una lista larga nadie lo encontraba */}
      {d.acciones.includes('despachar') && (
        <Despachar
          key={`${d.id}-${propias}`}
          d={d}
          online={online}
          onHecho={(r) => hecho(r)}
          onError={(e) => setError(e)}
        />
      )}

      <section className="card stack-sm" aria-labelledby="pedido-titulo">
        <h2 id="pedido-titulo">Lo que pidió la solicitud</h2>
        <p className="ayuda">La solicitud original no cambia. «Falta» descuenta lo ya enviado en otras remisiones.</p>
        <Tabla etiqueta="Lo pedido en la solicitud" columnas={COLUMNAS_PEDIDO}>
          {d.pedido.map((p) => (
            <tr key={p.material}>
              <td>{p.codigo}</td>
              <td>{p.nombre}</td>
              <td>{etiquetaUnidad(p.unidad)}</td>
              <td>{formatearDecimal(Number(p.pedido))}</td>
              <td>{formatearDecimal(Number(p.pendiente))}</td>
            </tr>
          ))}
        </Tabla>
        {s.observaciones && <p className="muted">Observaciones de la solicitud: {s.observaciones}</p>}
      </section>

      {editable ? (
        <Elementos
          key={vez}
          form={{ elementos: filas }}
          cambiar={(c) => editar(c.elementos)}
          catalogo={catalogo}
          titulo="Lo que se va a enviar"
          nombreTabla="Elementos del despacho"
          vacio="No hay elementos. Agrega al menos uno antes de generar la remisión."
          escaner
          control={elementos}
          onAMedias={setAMedias}
        />
      ) : (
        <RemisionGenerada d={d} />
      )}
      {!editable && (
        <AccionesRemision
          d={d}
          catalogo={catalogo}
          online={online}
          onHecho={(r) => hecho(r)}
          onVerActual={() => cargar({ forzar: true })}
        />
      )}

      {editable && (
        <div className="fila-botones">
          <button type="button" className="btn btn-sec txt-bad" onClick={() => setDescartando(true)} disabled={!online}>
            Descartar preparación
          </button>
          <button
            type="button"
            className={`btn ${sucio.current || aMedias ? 'btn-pri' : 'btn-sec'}`}
            onClick={guardar}
            disabled={!online || guardando || conflicto || cambioAjeno || !(sucio.current || aMedias)}
          >
            {guardando ? 'Guardando…' : sucio.current || aMedias ? 'Guardar cambios' : 'Guardado'}
          </button>
          {d.acciones.includes('generar') && (
            <button
              type="button"
              className="btn btn-pri"
              onClick={() => (elementos.current?.revisar() ? setError('') : setGenerando(true))}
              disabled={!online || sucio.current || conflicto || cambioAjeno || filas.length === 0}
            >
              Generar remisión
            </button>
          )}
        </div>
      )}
      {editable && sucio.current && <p className="ayuda">Guarda los cambios antes de generar la remisión.</p>}
      <Link to={`/solicitudes/${s.id}`}>Ver la solicitud</Link>
      {/* #165: quién hizo qué en esta remisión; solo para quien ve la bitácora */}
      {puede('bitacora.ver') && <HistorialCambios ruta={`/despachos/${d.id}/historial/`} version={d.version} />}

      {generando && (
        <DialogoGenerar
          d={d}
          filas={filas}
          onCerrar={() => setGenerando(false)}
          onGenerar={generar}
          onVerActual={() => {
            setGenerando(false)
            cargar({ forzar: true })
          }}
        />
      )}
      {descartando && (
        <DialogoDescartar
          d={d}
          onCerrar={() => setDescartando(false)}
          onDescartar={descartar}
          onVerActual={() => {
            setDescartando(false)
            cargar({ forzar: true })
          }}
        />
      )}
    </div>
  )
}

// Después de generar: lo que se envía (columna E) y lo que sigue faltando (columna P, foto al generar)
function RemisionGenerada({ d }) {
  return (
    <section className="card stack-sm" aria-labelledby="enviado-titulo">
      <h2 id="enviado-titulo">Lo que lleva la remisión</h2>
      <Tabla etiqueta="Elementos de la remisión" columnas={COLUMNAS_ENVIADO}>
        {d.elementos.map((e) => (
          <tr key={e.material}>
            <td>{e.codigo}</td>
            <td>
              {e.nombre}
              {e.observacion && <small className="muted"> · {e.observacion}</small>}
            </td>
            <td>{etiquetaUnidad(e.unidad)}</td>
            <td>{formatearDecimal(Number(e.cantidad))}</td>
            <td>{e.pendiente == null ? '—' : formatearDecimal(Number(e.pendiente))}</td>
          </tr>
        ))}
      </Tabla>
      {d.conductor && (
        <p>
          <strong>Despachada</strong> con {d.conductor} el {fmtFecha(d.despachada_en)} (despachó{' '}
          {d.despachada_por_nombre}). La recibe quien escanee el QR en la obra.
        </p>
      )}
    </section>
  )
}

// AUD-35: la preparación cambió con el diálogo abierto (otra persona guardó o generó). No se confirma sobre algo
// distinto de lo que se revisó: hay que cerrar y ver la versión actual
function AvisoCambio({ base, d, accion, onVerActual }) {
  return (
    <div className="msg-error stack-sm" role="alert">
      <p>
        <Icono n="alerta" size={18} />
        La preparación cambió mientras tenías esto abierto (versión {base.version} → {d.version}
        {d.estado !== base.estado ? `, ahora «${d.estado_nombre}»` : ''}). No se puede {accion} sobre lo que ya no es lo
        que revisaste.
      </p>
      <button type="button" className="btn btn-sec" onClick={onVerActual}>
        Cerrar y ver la versión actual
      </button>
    </div>
  )
}

// Lo que todavía faltaría después de enviar `filas`, según lo pedido (sin contar lo agregado por almacén)
function faltaria(d, filas) {
  const enviando = new Map(filas.map((f) => [f.material, f.cantidad]))
  return d.pedido
    .map((p) => ({ ...p, queda: Number(p.pendiente) - (enviando.get(p.material) || 0) }))
    .filter((p) => p.queda > 0)
}

// Confirmación de generar: el número se asigna al confirmar y ya no cambia (D9)
function DialogoGenerar({ d, filas, onCerrar, onGenerar, onVerActual }) {
  // AUD-35: lo revisado es lo que había al abrir; se genera con esa versión
  const { base, cambio } = useBase(d)
  const filasVistas = useRef(filas).current
  const queda = faltaria(base, filasVistas)
  const completa = queda.length === 0
  const [ultima, setUltima] = useState(completa)
  const [enviandoPeticion, setEnviandoPeticion] = useState(false)
  const bloqueado = cambio && !enviandoPeticion
  return (
    <Dialogo titulo="Generar la remisión" onCerrar={() => !enviandoPeticion && onCerrar()}>
      <div className="stack">
        <h2>Generar la remisión</h2>
        {bloqueado && <AvisoCambio base={base} d={d} accion="generar la remisión" onVerActual={onVerActual} />}
        <p>
          Se asigna el número siguiente de la serie y la remisión queda con {filasVistas.length}{' '}
          {filasVistas.length === 1 ? 'elemento' : 'elementos'}. Desde aquí, un cambio necesita una versión nueva con
          motivo.
        </p>
        <label className="check">
          <input type="checkbox" checked={ultima} onChange={(e) => setUltima(e.target.checked)} disabled={bloqueado} />
          <span>Es la última remisión de esta solicitud (queda «Remisionada completamente»)</span>
        </label>
        {completa ? (
          <p className="ayuda">Con esta remisión se envía todo lo que faltaba.</p>
        ) : ultima ? (
          // AUD-37: cerrar con saldo es una decisión; se muestra qué queda sin enviar (también va a la bitácora)
          <SinEnviar filas={queda}>
            <p>Si la marcas como la última, eso ya no se despacha. Queda anotado en la bitácora.</p>
          </SinEnviar>
        ) : (
          <p className="ayuda">Todavía queda algo pendiente: si no es la última, después se puede preparar otra.</p>
        )}
        <div className="fila-botones">
          <button type="button" className="btn btn-sec" onClick={onCerrar} disabled={enviandoPeticion}>
            Volver
          </button>
          <button
            type="button"
            className="btn btn-pri"
            disabled={enviandoPeticion || bloqueado}
            onClick={() => {
              setEnviandoPeticion(true)
              onGenerar(base, ultima)
            }}
          >
            {enviandoPeticion ? 'Generando…' : 'Generar'}
          </button>
        </div>
      </div>
    </Dialogo>
  )
}

function DialogoDescartar({ d, onCerrar, onDescartar, onVerActual }) {
  const { base, cambio } = useBase(d)
  const [enviando, setEnviando] = useState(false)
  const bloqueado = cambio && !enviando
  return (
    <Dialogo titulo="Descartar la preparación" onCerrar={() => !enviando && onCerrar()}>
      <div className="stack">
        <h2>Descartar la preparación</h2>
        {bloqueado && <AvisoCambio base={base} d={d} accion="descartar" onVerActual={onVerActual} />}
        <p>
          Se borra esta copia de trabajo (no tiene número). La solicitud {base.solicitud_datos.numero} sigue autorizada
          y se puede volver a preparar.
        </p>
        <div className="fila-botones">
          <button type="button" className="btn btn-sec" onClick={onCerrar} disabled={enviando}>
            Volver
          </button>
          <button
            type="button"
            className="btn btn-bad"
            disabled={enviando || bloqueado}
            onClick={() => {
              setEnviando(true)
              onDescartar(base)
            }}
          >
            {enviando ? 'Descartando…' : 'Descartar'}
          </button>
        </div>
      </div>
    </Dialogo>
  )
}

// Despachar (#43, D15): solo el nombre de quien la lleva, texto libre con sugerencias de los ya usados. No se
// asigna a nadie: la recibe quien escanee el QR en la obra (D16)
function Despachar({ d, online, onHecho, onError }) {
  const { avisar } = useApp()
  // AUD-35: se despacha la versión que la persona tenía a la vista; si llega otra (versión nueva), se avisa y no se
  // confirma hasta que ella diga que ya revisó la actual
  const [base, setBase] = useState(d)
  const cambio = d.id === base.id && d.version !== base.version
  const [conductor, setConductor] = useState('')
  const [error, setError] = useState('')
  const [enviando, setEnviando] = useState(false)
  async function despachar() {
    if (!conductor.trim()) return setError('Escribe el nombre de quien lleva la remisión.')
    setEnviando(true)
    setError('')
    try {
      const r = await api.post(`/despachos/${base.id}/despachar/`, { version: base.version, conductor })
      avisar(`Remisión ${r.numero_texto} despachada con ${r.conductor}. Ya la pueden recibir en la obra.`, 'ok')
      onHecho(r)
    } catch (e) {
      onError(e.message)
    } finally {
      setEnviando(false)
    }
  }
  return (
    <section className="card stack-sm" aria-labelledby="despachar-titulo">
      <h2 id="despachar-titulo">Despachar</h2>
      {cambio && !enviando && (
        <p className="msg-error" role="alert">
          <Icono n="alerta" size={18} />
          La remisión cambió mientras la tenías abierta (versión {base.version} → {d.version}). Revisa lo que lleva
          ahora antes de despacharla.{' '}
          <button type="button" className="btn btn-sec" onClick={() => setBase(d)}>
            Ya revisé la versión actual
          </button>
        </p>
      )}
      <TextoSugerencias
        etiqueta="Conductor"
        valor={conductor}
        onCambio={(v) => {
          setConductor(v)
          setError('')
        }}
        buscar={(q) => api.get(`/despachos/conductores/?q=${encodeURIComponent(q)}`)}
        placeholder="Nombre de quien la lleva"
        ayuda="Solo el nombre: puede ser el conductor o un operario en moto. Queda en la remisión por si pasa algo en el camino."
        error={error}
        requerido
      />
      <div className="fila-botones">
        <button type="button" className="btn btn-pri" onClick={despachar} disabled={!online || enviando || cambio}>
          {enviando ? 'Despachando…' : 'Despachar'}
        </button>
      </div>
    </section>
  )
}
