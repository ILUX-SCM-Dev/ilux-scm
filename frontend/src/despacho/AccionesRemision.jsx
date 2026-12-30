import { useEffect, useRef, useState } from 'react'
import { api, descargar } from '../api.js'
import Campo from '../componentes/campos/Campo.jsx'
import AvisoAMedias from '../componentes/AvisoAMedias.jsx'
import Dialogo from '../componentes/Dialogo.jsx'
import Icono from '../componentes/Icono.jsx'
import { useApp } from '../contexto.jsx'
import { formatearDecimal } from '../formato.js'
import { cantidadConUnidad, nombrador } from '../nombres.js'
import { useAMedias } from '../sinconexion/useAMedias.js'
import Elementos from '../solicitudes/Elementos.jsx'
import { fmtFecha } from '../util.js'
import { useBase } from '../vivo/useBase.js'
import { aEnvio, aFilas, iguales } from './filas.js'

// #44 (D7, D29): lo que se hace con una remisión ya generada. Modificar crea una versión nueva con motivo (la
// anterior se conserva); anular y "no llegó" piden motivo. Todo con señal (D11) y con la versión que se vio al
// empezar (AUD-35): si otra persona la cambió, se avisa y no se confirma.
export default function AccionesRemision({ d, catalogo, online, onHecho, onVerActual }) {
  const { avisar } = useApp()
  const avisarError = (m) => avisar(m, 'error')
  const [abierto, setAbierto] = useState(null) // 'modificar' | 'anular' | 'no_entregada'
  const a = d.acciones
  // AUD-129: lo cambiado para la versión nueva queda en el celular; al volver se abre donde iba
  const copia = useAMedias(`modificar_${d.id}`)
  const [vez, setVez] = useState(0)
  const seModifica = a.includes('modificar')
  useEffect(() => {
    if (!copia?.valor) return
    if (seModifica) setAbierto('modificar')
    else copia.borrar() // la anularon o ya se recibió: no sirve
  }, [copia, seModifica])
  const cerrar = () => {
    if (abierto === 'modificar') copia?.borrar()
    setAbierto(null)
  }
  const listo = (r) => {
    copia?.borrar()
    setAbierto(null)
    onHecho(r)
  }
  const bajar = (ruta) => descargar(`/despachos/${d.id}/${ruta}`).catch((e) => avisarError(e.message))
  return (
    <>
      <EstadoEspecial d={d} online={online} onError={avisarError} />
      {/* #45: PDF de consulta (con lo que pasó después) y Excel; el oficial de cada versión va en Versiones */}
      <div className="fila-izq">
        <button type="button" className="btn btn-sec" onClick={() => bajar('pdf/')} disabled={!online}>
          <Icono n="pdf" size={18} /> PDF de la remisión {d.numero_texto}
        </button>
        <button type="button" className="btn btn-sec" onClick={() => bajar('excel/')} disabled={!online}>
          <Icono n="excel" size={18} /> Excel de la remisión {d.numero_texto}
        </button>
      </div>
      {(a.includes('modificar') || a.includes('anular') || a.includes('no_entregada')) && abierto !== 'modificar' && (
        <div className="fila-botones">
          {a.includes('modificar') && (
            <button type="button" className="btn btn-sec" onClick={() => setAbierto('modificar')} disabled={!online}>
              Modificar (versión nueva)
            </button>
          )}
          {a.includes('no_entregada') && (
            <button type="button" className="btn btn-sec" onClick={() => setAbierto('no_entregada')} disabled={!online}>
              No llegó a la obra
            </button>
          )}
          {a.includes('anular') && (
            <button
              type="button"
              className="btn btn-sec txt-bad"
              onClick={() => setAbierto('anular')}
              disabled={!online}
            >
              Anular
            </button>
          )}
        </div>
      )}
      {!online && a.length > 0 && <p className="ayuda">Sin conexión: estas acciones necesitan señal.</p>}
      {abierto === 'modificar' && (
        <Modificar
          key={vez}
          d={d}
          copia={copia}
          catalogo={catalogo}
          onCerrar={cerrar}
          onHecho={listo}
          onVerActual={onVerActual}
          onEmpezar={() => {
            copia.borrar()
            setVez((n) => n + 1)
          }}
        />
      )}
      {abierto === 'anular' && (
        <DialogoMotivo
          d={d}
          titulo="Anular la remisión"
          ruta="anular"
          boton="Anular"
          peligro
          texto={
            <>
              La remisión {d.numero_texto} queda anulada: deja de contar en el saldo y su número no se vuelve a usar.
              Sus versiones se conservan.
              {d.es_ultima && d.solicitud_datos.estado === 'REMISIONADA' && (
                <strong>
                  {' '}
                  Es la última de una solicitud ya cerrada: la solicitud sigue «Remisionada» (no se reabre sola).
                </strong>
              )}
            </>
          }
          onCerrar={cerrar}
          onHecho={listo}
          onVerActual={onVerActual}
        />
      )}
      {abierto === 'no_entregada' && (
        <DialogoMotivo
          d={d}
          titulo="La remisión no llegó a la obra"
          ruta="no-entregada"
          boton="Marcar como pendiente de entrega"
          texto="Para un siniestro, una no entrega u otra causa. Sigue contando como enviada; después se puede volver a despachar, modificar o anular."
          onCerrar={cerrar}
          onHecho={listo}
          onVerActual={onVerActual}
        />
      )}
      <Historial d={d} online={online} onError={avisarError} />
    </>
  )
}

function EstadoEspecial({ d, online, onError }) {
  const rec = d.recepcion
  if (rec) {
    // RN8 (#157): la API dice si la firma es de la versión que se muestra. Si no, se avisa y las novedades se
    // comparan con la versión que se firmó, no con la vigente.
    const otraVersion = rec.firmo_esta_version === false
    const firmada = otraVersion ? (d.versiones || []).find((v) => v.numero === rec.version) : null
    const porElemento = new Map(((otraVersion ? firmada?.elementos : d.elementos) || []).map((e) => [e.material, e]))
    const novedades = rec.elementos.filter((x) => x.resultado === 'NOVEDAD')
    const nombre = nombrador([...porElemento.values()]) // AUD-112: por su nombre, no por su código
    return (
      <section className="card stack-sm" aria-labelledby="recepcion-titulo">
        <h2 id="recepcion-titulo">Recepción</h2>
        {otraVersion ? (
          <p className="msg-aviso" role="status">
            <Icono n="alerta" size={18} />
            {rec.aviso}
          </p>
        ) : (
          <p>
            Recibida por <strong>{rec.receptor_nombre}</strong> el{' '}
            {fmtFecha(rec.firmada_en_dispositivo || rec.recibida_en)}{' '}
            {rec.con_novedades ? 'con novedades' : 'sin novedades'}.
          </p>
        )}
        {novedades.length > 0 && otraVersion && <p className="muted">Novedades de la versión {rec.version}:</p>}
        {novedades.length > 0 && (
          <ul>
            {novedades.map((x) => {
              const e = porElemento.get(x.material)
              return (
                <li key={x.elemento}>
                  <strong>{e ? nombre(e) : 'Elemento que ya no está en la remisión'}</strong>: llegó{' '}
                  {formatearDecimal(Number(x.recibido))}
                  {e ? ` de ${cantidadConUnidad(e.cantidad, e.unidad)}` : ''}. {x.novedad}
                </li>
              )
            })}
          </ul>
        )}
        <BotonSoporte rec={rec} online={online} onError={onError} />
      </section>
    )
  }
  if (d.estado === 'ANULADA')
    return (
      <p className="msg-error" role="status">
        <Icono n="alerta" size={18} />
        Anulada por {d.anulada_por_nombre} el {fmtFecha(d.anulada_en)} · Motivo: {d.motivo_anulacion}
      </p>
    )
  if (d.estado === 'PENDIENTE_ENTREGA')
    return (
      <p className="msg-error" role="status">
        <Icono n="alerta" size={18} />
        No llegó a la obra (marcado por {d.no_entregada_por_nombre} el {fmtFecha(d.no_entregada_en)}). Motivo:{' '}
        {d.motivo_no_entrega}
      </p>
    )
  return null
}

// #51: el soporte de recepción. El PDF (versión firmada, guardado al recibir) y su Excel (se arma al pedirlo).
// Se descargan con señal.
export function BotonSoporte({ rec, online, onError }) {
  const bajar = (ext) =>
    descargar(`/recepciones/${rec.id}/${ext}/`, `Soporte_recepcion.${ext === 'pdf' ? 'pdf' : 'xlsx'}`).catch((e) =>
      onError(e.message),
    )
  return (
    <div className="fila-izq">
      <button type="button" className="btn btn-sec" onClick={() => bajar('pdf')} disabled={!online}>
        <Icono n="pdf" size={18} /> Soporte de recepción
      </button>
      <button type="button" className="btn btn-sec" onClick={() => bajar('excel')} disabled={!online}>
        <Icono n="excel" size={18} /> Excel del soporte
      </button>
      {!online && <span className="ayuda">Necesitas conexión para descargarlo.</span>}
    </div>
  )
}

function AvisoCambio({ base, d, onVerActual, boton = 'Ver la versión actual' }) {
  return (
    <div className="msg-error stack-sm" role="alert">
      <p>
        <Icono n="alerta" size={18} />
        La remisión cambió mientras tenías esto abierto (versión {base.version} → {d.version}).
      </p>
      <button type="button" className="btn btn-sec" onClick={onVerActual}>
        {boton}
      </button>
    </div>
  )
}

function Motivo({ valor, onCambio, error }) {
  return (
    <Campo etiqueta="Motivo" requerido error={error} ayuda="Queda en la bitácora y en la remisión.">
      {(a) => <textarea {...a} rows={3} maxLength={1000} value={valor} onChange={(e) => onCambio(e.target.value)} />}
    </Campo>
  )
}

// Editor de la versión nueva: parte de lo vigente; el motivo es obligatorio y nada cambia hasta confirmar
function Modificar({ d, copia, catalogo, onCerrar, onHecho, onVerActual, onEmpezar }) {
  const { avisar } = useApp()
  const [retomado, setRetomado] = useState(copia?.valor)
  const { base, cambio } = useBase(d, retomado?.d)
  const decimales = new Map(catalogo.map((m) => [m.id, m.admite_decimales]))
  const [filas, setFilas] = useState(
    () =>
      retomado?.filas ??
      aFilas(base.elementos).map((f) => ({ ...f, admite_decimales: decimales.get(f.material) ?? true })),
  )
  const [motivo, setMotivo] = useState(retomado?.motivo ?? '')
  const [error, setError] = useState('')
  const [enviando, setEnviando] = useState(false)
  const elementos = useRef(null)
  const [aMedias, setAMedias] = useState('') // un elemento sin agregar o una fila a medio cambiar (AUD-127)
  const sinCambios = iguales(filas, aFilas(base.elementos))
  useEffect(() => {
    if (!copia) return
    if (sinCambios && !motivo.trim()) copia.borrar()
    else copia.guardar({ d: base, filas, motivo })
  }, [copia, base, filas, motivo, sinCambios])
  async function guardar() {
    if (elementos.current?.revisar()) return setError('')
    if (!motivo.trim()) return setError('Escribe el motivo: queda en la bitácora y en la remisión.')
    setEnviando(true)
    try {
      const r = await api.post(`/despachos/${base.id}/modificar/`, {
        version: base.version,
        motivo: motivo.trim(),
        elementos: aEnvio(filas),
      })
      avisar(`Remisión ${r.numero_texto}: versión ${r.version_vigente} guardada`, 'ok')
      onHecho(r)
    } catch (e) {
      setError(e.message)
      setEnviando(false)
    }
  }
  return (
    <section className="card stack" aria-labelledby="modificar-titulo">
      <h2 id="modificar-titulo">Modificar la remisión {d.numero_texto} (versión nueva)</h2>
      <p className="ayuda">
        La versión {base.version_vigente} se conserva tal cual. El número de la remisión no cambia. Para quitar todo,
        anula la remisión.
      </p>
      {cambio && !enviando && (
        <AvisoCambio
          base={base}
          d={d}
          boton="Ver la versión actual (descarta mis cambios)"
          onVerActual={() => {
            onEmpezar()
            onVerActual()
          }}
        />
      )}
      {retomado && !cambio && !enviando && <AvisoAMedias onSeguir={() => setRetomado(null)} onEmpezar={onEmpezar} />}
      <Elementos
        form={{ elementos: filas }}
        cambiar={(c) => setFilas(c.elementos)}
        catalogo={catalogo}
        titulo="Lo que llevará la versión nueva"
        nombreTabla="Elementos de la versión nueva"
        vacio="Una versión no puede quedar vacía: si ya no va nada, anula la remisión."
        control={elementos}
        onAMedias={setAMedias}
      />
      <Motivo valor={motivo} onCambio={(v) => (setMotivo(v), setError(''))} error={error} />
      <div className="fila-botones">
        <button type="button" className="btn btn-sec" onClick={onCerrar} disabled={enviando}>
          Cancelar
        </button>
        <button
          type="button"
          className="btn btn-pri"
          onClick={guardar}
          disabled={enviando || cambio || (!aMedias && (sinCambios || filas.length === 0))}
        >
          {enviando ? 'Guardando…' : 'Guardar versión nueva'}
        </button>
      </div>
      {/* Un botón apagado siempre dice por qué */}
      {!enviando && !cambio && (aMedias || sinCambios || filas.length === 0) && (
        <p className="ayuda">
          {aMedias ||
            (sinCambios
              ? 'Para guardar una versión nueva, cambia, agrega o quita un elemento de la lista.'
              : 'La lista quedó vacía. Agrega al menos un elemento o, si ya no va nada, anula la remisión.')}
        </p>
      )}
    </section>
  )
}

function DialogoMotivo({ d, titulo, ruta, boton, texto, peligro, onCerrar, onHecho, onVerActual }) {
  const { avisar } = useApp()
  const { base, cambio } = useBase(d)
  const [motivo, setMotivo] = useState('')
  const [error, setError] = useState('')
  const [enviando, setEnviando] = useState(false)
  const bloqueado = cambio && !enviando
  async function confirmar() {
    if (!motivo.trim()) return setError('Escribe el motivo.')
    setEnviando(true)
    try {
      const r = await api.post(`/despachos/${base.id}/${ruta}/`, { version: base.version, motivo: motivo.trim() })
      avisar(`Remisión ${r.numero_texto}: ${r.estado_nombre}`, 'ok')
      onHecho(r)
    } catch (e) {
      setError(e.message)
      setEnviando(false)
    }
  }
  return (
    <Dialogo titulo={titulo} onCerrar={() => !enviando && onCerrar()}>
      <div className="stack">
        <h2>{titulo}</h2>
        {bloqueado && <AvisoCambio base={base} d={d} onVerActual={onVerActual} />}
        <p>{texto}</p>
        <Motivo valor={motivo} onCambio={(v) => (setMotivo(v), setError(''))} error={error} />
        <div className="fila-botones">
          <button type="button" className="btn btn-sec" onClick={onCerrar} disabled={enviando}>
            Volver
          </button>
          <button
            type="button"
            className={peligro ? 'btn btn-bad' : 'btn btn-pri'}
            onClick={confirmar}
            disabled={enviando || bloqueado}
          >
            {enviando ? 'Guardando…' : boton}
          </button>
        </div>
      </div>
    </Dialogo>
  )
}

// Versiones anteriores (D7): cada una con su motivo, fecha y lo que llevaba (de su foto)
function Historial({ d, online, onError }) {
  const versiones = d.versiones || []
  const anteriores = versiones.filter((v) => !v.vigente)
  const oficial = (n) => descargar(`/despachos/${d.id}/pdf/?version=${n}`).catch((e) => onError(e.message))
  if (!versiones.length) return null
  if (!anteriores.length)
    return (
      <p className="ayuda">
        PDF oficial de la versión {d.version_vigente} (lo emitido, sin cambios posteriores):{' '}
        <button type="button" className="btn-link" onClick={() => oficial(d.version_vigente)} disabled={!online}>
          descargar
        </button>
      </p>
    )
  return (
    <section className="card stack-sm" aria-labelledby="versiones-titulo">
      <h2 id="versiones-titulo">Versiones</h2>
      <p>
        Vigente: versión {d.version_vigente}
        {d.versiones[0].motivo && ` · motivo: ${d.versiones[0].motivo}`} · {d.versiones[0].creada_por_nombre},{' '}
        {fmtFecha(d.versiones[0].creada_en)} ·{' '}
        <button type="button" className="btn-link" onClick={() => oficial(d.version_vigente)} disabled={!online}>
          PDF oficial de la versión {d.version_vigente}
        </button>
      </p>
      {anteriores.map((v) => (
        <details key={v.numero}>
          <summary>
            Versión {v.numero} · {v.motivo || 'original'} · {v.creada_por_nombre}, {fmtFecha(v.creada_en)}
          </summary>
          <button type="button" className="btn-link" onClick={() => oficial(v.numero)} disabled={!online}>
            PDF oficial de la versión {v.numero}
          </button>
          {v.elementos ? (
            <ul>
              {v.elementos.map((e) => (
                <li key={e.material}>
                  {nombrador(v.elementos)(e)}: {cantidadConUnidad(e.cantidad, e.unidad)}
                </li>
              ))}
            </ul>
          ) : (
            <p className="muted">Generada antes de que se guardara la foto de cada versión.</p>
          )}
        </details>
      ))}
    </section>
  )
}
