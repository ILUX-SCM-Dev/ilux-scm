import { useEffect, useState } from 'react'
import { api, blobUrl } from '../api.js'
import Dialogo from '../componentes/Dialogo.jsx'
import Icono from '../componentes/Icono.jsx'
import { usePadFirma } from '../componentes/usePadFirma.js'
import { useApp } from '../contexto.jsx'
import { fmtFecha } from '../util.js'
import Elementos from './Elementos.jsx'
import { aPayload, desdeApi } from './formulario.js'
import InfoOperativa from './InfoOperativa.jsx'
import { CAMPOS_REVISION, mensajeError, NOMBRES_CAMPO, valorTexto } from './revisionDatos.js'

// Revisión de la líder (#34) y autorización con firma (#35). Todo requiere conexión (D11): no entra a la cola.
// La API vuelve a revisar perfil, estado y versión; la pantalla solo muestra los botones que le manda (`acciones`).

function useEnviar(onHecho) {
  const { avisar } = useApp()
  const [enviando, setEnviando] = useState(false)
  const [error, setError] = useState('')
  async function enviar(fn, ok) {
    setEnviando(true)
    setError('')
    try {
      const r = await fn()
      avisar(typeof ok === 'function' ? ok(r) : ok, 'ok')
      onHecho(r)
      return true
    } catch (e) {
      setError(mensajeError(e))
      if (e.codigo === 'version' || e.codigo === 'estado') onHecho(null)
      return false
    } finally {
      setEnviando(false)
    }
  }
  return { enviar, enviando, error, setError }
}

function Fallo({ texto }) {
  if (!texto) return null
  return (
    <p className="msg-error" role="alert">
      <Icono n="alerta" size={18} />
      {texto}
    </p>
  )
}

function RecuadroFirma({ pad }) {
  return (
    <div className="firma-caja">
      <canvas
        ref={pad.canvas}
        className="firma-canvas"
        data-testid="firma-canvas"
        aria-label="Recuadro de firma. Dibuja con el dedo o el mouse."
      />
      {pad.vacia && <span className="firma-hint">Firme aquí</span>}
    </div>
  )
}

// ---------------------------------------------------------------- devolver (#34)

function DialogoDevolver({ s, onCerrar, onHecho }) {
  const [motivo, setMotivo] = useState('')
  const { enviar, enviando, error, setError } = useEnviar(onHecho)
  async function confirmar() {
    if (!motivo.trim()) return setError('Escribe el motivo: el solicitante lo verá para corregir.')
    const ok = await enviar(
      () => api.post(`/solicitudes/${s.id}/devolver/`, { comentario: motivo.trim(), version: s.version }),
      `Solicitud ${s.numero_mostrado} devuelta para corrección`,
    )
    if (ok) onCerrar()
  }
  return (
    <Dialogo titulo="Devolver para corrección" onCerrar={() => !enviando && onCerrar()}>
      <div className="stack">
        <h2>Devolver para corrección</h2>
        <label>
          Motivo
          <textarea value={motivo} onChange={(e) => setMotivo(e.target.value)} rows={4} maxLength={2000} />
        </label>
        <p className="ayuda">{s.solicitante_nombre} recibe el aviso y ve este motivo al abrir la solicitud.</p>
        <Fallo texto={error} />
        <div className="fila-botones">
          <button type="button" className="btn btn-sec" onClick={onCerrar} disabled={enviando}>
            Cancelar
          </button>
          <button type="button" className="btn btn-pri" onClick={confirmar} disabled={enviando}>
            {enviando ? 'Devolviendo…' : 'Devolver'}
          </button>
        </div>
      </div>
    </Dialogo>
  )
}

// ---------------------------------------------------------------- aprobar y firmar (#35)

// modo: 'aprobar' (revisión: con firma o sin ella) o 'firmar' (pendiente de autorización: firma obligatoria)
function DialogoFirma({ s, modo, onCerrar, onHecho }) {
  const { user } = useApp()
  const pad = usePadFirma()
  const { enviar, enviando, error, setError } = useEnviar(onHecho)
  const aprobar = modo === 'aprobar'

  async function confirmar(conFirma) {
    if (conFirma && pad.estaVacia()) return setError('Firma en el recuadro o aprueba sin firmar.')
    const firma = conFirma ? { firma: pad.imagen() } : {}
    const ok = await enviar(
      () =>
        api.post(`/solicitudes/${s.id}/${aprobar ? 'aprobar-revision' : 'firmar'}/`, { version: s.version, ...firma }),
      (r) => `Solicitud ${s.numero_mostrado}: ${r.estado_nombre}`,
    )
    if (ok) onCerrar()
  }

  return (
    <Dialogo
      titulo={aprobar ? 'Aprobar la revisión' : 'Firmar la autorización'}
      foco="caja"
      onCerrar={() => !enviando && onCerrar()}
    >
      <div className="stack">
        <div className="modal-cab">
          <h2>{aprobar ? 'Aprobar la revisión' : 'Firmar la autorización'}</h2>
          <p className="muted">
            Solicitud {s.numero_mostrado} · la firma queda a nombre de {user.nombre || user.username}.
          </p>
        </div>
        <RecuadroFirma pad={pad} />
        <p className="ayuda">
          {aprobar
            ? s.tipo_cotizacion
              ? 'Tiene Cotización: además de la firma falta marcar la aprobación del cliente.'
              : 'Con tu firma queda autorizada para almacén. Sin firmar, pasa al director para que la firme.'
            : 'Al firmar queda autorizada para almacén y se avisa al equipo de almacén.'}
        </p>
        <Fallo texto={error} />
        <div className="fila-botones">
          <button type="button" className="btn btn-sec" onClick={pad.limpiar} disabled={enviando}>
            Limpiar
          </button>
          <button type="button" className="btn btn-sec" onClick={onCerrar} disabled={enviando}>
            Cancelar
          </button>
          {aprobar && (
            <button type="button" className="btn btn-sec" onClick={() => confirmar(false)} disabled={enviando}>
              Aprobar sin firmar
            </button>
          )}
          <button type="button" className="btn btn-pri" onClick={() => confirmar(true)} disabled={enviando}>
            {enviando ? 'Guardando…' : aprobar ? 'Aprobar y firmar' : 'Firmar y autorizar'}
          </button>
        </div>
      </div>
    </Dialogo>
  )
}

function DialogoCliente({ s, onCerrar, onHecho }) {
  const [nota, setNota] = useState('')
  const { enviar, enviando, error } = useEnviar(onHecho)
  async function confirmar() {
    const ok = await enviar(
      () => api.post(`/solicitudes/${s.id}/aprobacion-cliente/`, { nota: nota.trim(), version: s.version }),
      (r) => `Aprobación del cliente marcada. Solicitud ${s.numero_mostrado}: ${r.estado_nombre}`,
    )
    if (ok) onCerrar()
  }
  const firmada = s.autorizaciones?.length > 0
  return (
    <Dialogo titulo="Aprobación del cliente" onCerrar={() => !enviando && onCerrar()}>
      <div className="stack">
        <h2>Cotización aprobada por el cliente</h2>
        <p className="muted">Se marca a mano, sin adjuntar soportes.</p>
        <label>
          Nota (opcional)
          <textarea value={nota} onChange={(e) => setNota(e.target.value)} rows={3} maxLength={500} />
        </label>
        <p className="ayuda">
          {firmada
            ? 'Ya tiene firma: queda autorizada para almacén.'
            : 'Aún no tiene firma: queda pendiente de autorización.'}
        </p>
        <Fallo texto={error} />
        <div className="fila-botones">
          <button type="button" className="btn btn-sec" onClick={onCerrar} disabled={enviando}>
            Cancelar
          </button>
          <button type="button" className="btn btn-pri" onClick={confirmar} disabled={enviando}>
            {enviando ? 'Guardando…' : 'Marcar aprobada'}
          </button>
        </div>
      </div>
    </Dialogo>
  )
}

// ---------------------------------------------------------------- cancelar (#36, D7)

function DialogoCancelar({ s, onCerrar, onHecho }) {
  const [motivo, setMotivo] = useState('')
  const { enviar, enviando, error, setError } = useEnviar(onHecho)
  async function confirmar() {
    if (!motivo.trim()) return setError('Escribe el motivo de la cancelación.')
    const ok = await enviar(
      () => api.post(`/solicitudes/${s.id}/cancelar/`, { motivo: motivo.trim(), version: s.version }),
      `Solicitud ${s.numero_mostrado} cancelada`,
    )
    if (ok) onCerrar()
  }
  return (
    <Dialogo titulo="Cancelar la solicitud" onCerrar={() => !enviando && onCerrar()}>
      <div className="stack">
        <h2>Cancelar la solicitud {s.numero_mostrado}</h2>
        <label>
          Motivo
          <textarea value={motivo} onChange={(e) => setMotivo(e.target.value)} rows={3} maxLength={2000} />
        </label>
        <p className="ayuda">
          No se puede deshacer. Sigue visible en el historial con el motivo y su número no se vuelve a usar.
          {s.estado === 'AUTORIZADA' ? ' Se avisa a almacén.' : ''}
        </p>
        <Fallo texto={error} />
        <div className="fila-botones">
          <button type="button" className="btn btn-sec" onClick={onCerrar} disabled={enviando}>
            Volver
          </button>
          <button type="button" className="btn btn-bad" onClick={confirmar} disabled={enviando}>
            {enviando ? 'Cancelando…' : 'Cancelar la solicitud'}
          </button>
        </div>
      </div>
    </Dialogo>
  )
}

// ---------------------------------------------------------------- botones

export function AccionesRevision({ s, onHecho, onModificar }) {
  const { online } = useApp()
  const [abierto, setAbierto] = useState(null)
  const a = s.acciones || []
  const revisar = s.estado === 'EN_REVISION' && a.includes('devolver')
  const autorizar = a.includes('aprobacion_cliente') || a.includes('firmar')
  // El solicitante cancela su borrador desde el formulario; aquí, lo que ya está en el servidor (#36)
  const cancelar = a.includes('cancelar')
  if (!revisar && !autorizar && !cancelar) return null
  const cerrar = () => setAbierto(null)
  return (
    <section className="card stack-sm" aria-labelledby="rev-titulo">
      <h2 id="rev-titulo">{revisar ? 'Revisión' : autorizar ? 'Autorización' : 'Acciones'}</h2>
      {!online && (
        <p className="ayuda" role="status">
          Sin conexión: revisar, devolver, firmar y cancelar necesitan señal.
        </p>
      )}
      <div className="fila-botones">
        {revisar && (
          <>
            <button type="button" className="btn btn-sec" onClick={onModificar} disabled={!online}>
              Modificar
            </button>
            <button type="button" className="btn btn-sec" onClick={() => setAbierto('devolver')} disabled={!online}>
              Devolver para corrección
            </button>
            <button type="button" className="btn btn-pri" onClick={() => setAbierto('aprobar')} disabled={!online}>
              Aprobar
            </button>
          </>
        )}
        {a.includes('aprobacion_cliente') && (
          <button type="button" className="btn btn-pri" onClick={() => setAbierto('cliente')} disabled={!online}>
            Marcar aprobación del cliente
          </button>
        )}
        {a.includes('firmar') && (
          <button type="button" className="btn btn-pri" onClick={() => setAbierto('firmar')} disabled={!online}>
            Firmar autorización
          </button>
        )}
        {cancelar && (
          <button
            type="button"
            className="btn btn-sec txt-bad"
            onClick={() => setAbierto('cancelar')}
            disabled={!online}
          >
            Cancelar solicitud
          </button>
        )}
      </div>
      {abierto === 'devolver' && <DialogoDevolver s={s} onCerrar={cerrar} onHecho={onHecho} />}
      {abierto === 'aprobar' && <DialogoFirma s={s} modo="aprobar" onCerrar={cerrar} onHecho={onHecho} />}
      {abierto === 'firmar' && <DialogoFirma s={s} modo="firmar" onCerrar={cerrar} onHecho={onHecho} />}
      {abierto === 'cliente' && <DialogoCliente s={s} onCerrar={cerrar} onHecho={onHecho} />}
      {abierto === 'cancelar' && <DialogoCancelar s={s} onCerrar={cerrar} onHecho={onHecho} />}
    </section>
  )
}

// ---------------------------------------------------------------- modificar (#34)

export function EditarRevision({ s, onHecho, onCancelar }) {
  const { maestros, online } = useApp()
  const catalogo = maestros.catalogo || []
  const [form, setForm] = useState(() => desdeApi(s, catalogo))
  const [actividades, setActividades] = useState(() => (s.actividades || []).join('\n'))
  const { enviar, enviando, error, setError } = useEnviar(onHecho)
  const cambiar = (c) => setForm((f) => ({ ...f, ...c }))

  async function guardar() {
    if (!form.elementos.length) return setError('Debe quedar al menos un elemento.')
    if (!form.fecha_requerida) return setError('Falta la fecha requerida.')
    const todo = aPayload({ ...form, actividades: actividades.split('\n') })
    const datos = Object.fromEntries(CAMPOS_REVISION.map((k) => [k, todo[k]]))
    await enviar(
      () => api.patch(`/solicitudes/${s.id}/`, { ...datos, version: s.version }),
      'Cambios guardados. Quedan en la bitácora con el valor anterior y el nuevo.',
    )
  }

  return (
    <div className="stack">
      <section className="card stack" aria-labelledby="rev-editar">
        <h2 id="rev-editar">Modificar en la revisión</h2>
        <p className="ayuda">Cada cambio queda en la bitácora con el valor anterior y el nuevo.</p>
        <div className="grid2">
          <label>
            Fecha requerida
            <input
              type="date"
              value={form.fecha_requerida || ''}
              onChange={(e) => cambiar({ fecha_requerida: e.target.value })}
            />
          </label>
        </div>
        <label>
          Actividades (una por línea)
          <textarea value={actividades} onChange={(e) => setActividades(e.target.value)} rows={4} />
        </label>
        <label>
          Observaciones
          <textarea value={form.observaciones} onChange={(e) => cambiar({ observaciones: e.target.value })} rows={3} />
        </label>
      </section>
      <Elementos form={form} cambiar={cambiar} catalogo={catalogo} />
      <InfoOperativa form={form} cambiar={cambiar} />
      <Fallo texto={error} />
      <div className="fila-botones">
        <button type="button" className="btn btn-sec" onClick={onCancelar} disabled={enviando}>
          Descartar cambios
        </button>
        <button type="button" className="btn btn-pri" onClick={guardar} disabled={enviando || !online}>
          {enviando ? 'Guardando…' : 'Guardar cambios'}
        </button>
      </div>
    </div>
  )
}

// ---------------------------------------------------------------- firmas e historial de cambios

// La imagen solo llega a quien la puede ver (D1): sin firma_url no se pide nada
export function ImagenFirma({ url, nombre }) {
  const [src, setSrc] = useState('')
  useEffect(() => {
    let u = ''
    let vivo = true
    blobUrl(url.replace(/^\/api/, ''))
      .then((x) => {
        u = x
        if (vivo) setSrc(x)
      })
      .catch(() => {})
    return () => {
      vivo = false
      if (u) URL.revokeObjectURL(u)
    }
  }, [url])
  if (!src) return null
  return <img className="firma-img" src={src} alt={`Firma de ${nombre}`} />
}

// Bitácora de esta solicitud (#34): quién cambió qué. Solo para quien ve la bitácora (líder, director, admin).
export function HistorialCambios({ id, version }) {
  const { online } = useApp()
  const [filas, setFilas] = useState(null)
  useEffect(() => {
    if (!online) return
    let vivo = true
    api
      .get(`/solicitudes/${id}/historial/`)
      .then((r) => vivo && setFilas(r))
      .catch(() => vivo && setFilas(null))
    return () => {
      vivo = false
    }
  }, [id, version, online])
  if (!filas?.length) return null
  return (
    <section className="card stack-sm" aria-labelledby="det-bitacora">
      <h2 id="det-bitacora">Cambios registrados</h2>
      <ul className="historial">
        {filas.map((r, i) => (
          <li key={i}>
            {fmtFecha(r.fecha)} · {r.usuario_nombre} · {r.accion_nombre}
            {r.detalle ? `: ${r.detalle}` : ''}
            {r.accion === 'MODIFICAR' && (
              <ul className="cambios">
                {Object.entries(r.cambios || {}).map(([campo, par]) => (
                  <li key={campo}>
                    <strong>{NOMBRES_CAMPO[campo] || campo}:</strong> {valorTexto(par?.[0])} → {valorTexto(par?.[1])}
                  </li>
                ))}
              </ul>
            )}
          </li>
        ))}
      </ul>
    </section>
  )
}
