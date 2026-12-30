import { useEffect, useRef, useState } from 'react'
import { api, blobUrl } from '../api.js'
import AvisoAMedias from '../componentes/AvisoAMedias.jsx'
import Dialogo from '../componentes/Dialogo.jsx'
import { numeroPorCorregir } from '../componentes/campos/index.js'
import Icono from '../componentes/Icono.jsx'
import { usePadFirma } from '../componentes/usePadFirma.js'
import { useApp } from '../contexto.jsx'
import { explicaBotones, opcionesAprobar, quedo, sigueSolicitud } from '../queSigue.js'
import Elementos from './Elementos.jsx'
import { aPayload, desdeApi } from './formulario.js'
import InfoOperativa from './InfoOperativa.jsx'
import { CAMPOS_REVISION, camposCambiados, mensajeError, NOMBRES_CAMPO } from './revisionDatos.js'
import { useBase } from '../vivo/useBase.js'

// Revisión de la líder (#34) y autorización con firma (#35). Todo requiere conexión (D11): no entra a la cola.
// La API vuelve a revisar perfil, estado y versión; la pantalla solo muestra los botones que le manda (`acciones`).
//
// AUD-15 / AUD-20: cada diálogo y el formulario guardan la versión que la persona vio al abrirlos (`base`) y la
// mandan tal cual. Si la solicitud cambia mientras están abiertos (aviso en vivo o respuesta 409), no se manda nada
// con la versión nueva: se avisa, se conserva lo escrito y la persona decide. Una firma nunca se aplica a un
// contenido distinto del que revisó.

const esConflicto = (e) => e?.codigo === 'version' || e?.codigo === 'estado'

// Lo que la persona vio al abrir (inmutable mientras el diálogo o el formulario sigan abiertos)
function useEnviar(onHecho) {
  const { avisar } = useApp()
  const [enviando, setEnviando] = useState(false)
  const [error, setError] = useState('')
  const [conflicto, setConflicto] = useState(false)
  const [listo, setListo] = useState(false) // ya se guardó: el cambio de versión que sigue es el propio
  const vivo = useRef(true)
  useEffect(
    () => () => {
      vivo.current = false
    },
    [],
  )
  async function enviar(fn, ok) {
    setEnviando(true)
    setError('')
    try {
      const r = await fn()
      setListo(true)
      avisar(typeof ok === 'function' ? ok(r) : ok, 'ok')
      onHecho(r)
      return true
    } catch (e) {
      if (!vivo.current) return false
      setError(mensajeError(e))
      // Conflicto: no se cierra nada ni se reintenta con otra versión; la persona decide (AUD-20)
      if (esConflicto(e)) setConflicto(true)
      return false
    } finally {
      if (vivo.current) setEnviando(false)
    }
  }
  return { enviar, enviando, error, setError, conflicto, listo }
}

// Aviso dentro de un diálogo cuando la solicitud cambió mientras estaba abierto (AUD-15)
function AvisoCambio({ base, s, accion, onVerActual }) {
  return (
    <div className="msg-error stack-sm" role="alert">
      <p>
        <Icono n="alerta" size={18} />
        La solicitud cambió mientras tenías esto abierto (versión {base.version} → {s.version}
        {s.estado !== base.estado ? `, ahora «${s.estado_nombre}»` : ''}). No se puede {accion} sobre lo que ya no es lo
        que revisaste.
      </p>
      <button type="button" className="btn btn-sec" onClick={onVerActual}>
        Cerrar y revisar la versión actual
      </button>
    </div>
  )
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

function DialogoDevolver({ s, onCerrar, onHecho, onRecargar }) {
  const { user } = useApp()
  const [motivo, setMotivo] = useState('')
  const { enviar, enviando, error, setError, conflicto, listo } = useEnviar(onHecho)
  const { base, cambio } = useBase(s)
  const bloqueado = (cambio || conflicto) && !listo
  const verActual = () => {
    onCerrar()
    onRecargar()
  }
  async function confirmar() {
    if (!motivo.trim()) return setError('Escribe el motivo: el solicitante lo verá para corregir.')
    const ok = await enviar(
      () => api.post(`/solicitudes/${base.id}/devolver/`, { comentario: motivo.trim(), version: base.version }),
      (r) => quedo(`La solicitud ${s.numero_mostrado}`, r.estado_nombre, sigueSolicitud(r, { id: user.id })),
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
        {bloqueado ? (
          <AvisoCambio base={base} s={s} accion="devolver" onVerActual={verActual} />
        ) : (
          <Fallo texto={error} />
        )}
        <div className="fila-botones">
          <button type="button" className="btn btn-sec" onClick={onCerrar} disabled={enviando}>
            Cancelar
          </button>
          <button type="button" className="btn btn-pri" onClick={confirmar} disabled={enviando || bloqueado}>
            {enviando ? 'Devolviendo…' : 'Devolver'}
          </button>
        </div>
      </div>
    </Dialogo>
  )
}

// ---------------------------------------------------------------- aprobar y firmar (#35)

// modo: 'aprobar' (revisión: con firma o sin ella) o 'firmar' (pendiente de autorización: firma obligatoria)
function DialogoFirma({ s, modo, onCerrar, onHecho, onRecargar }) {
  const { user } = useApp()
  const pad = usePadFirma()
  const { enviar, enviando, error, setError, conflicto, listo } = useEnviar(onHecho)
  const { base, cambio } = useBase(s)
  const bloqueado = (cambio || conflicto) && !listo
  const verActual = () => {
    onCerrar()
    onRecargar()
  }
  const aprobar = modo === 'aprobar'
  const opciones = opcionesAprobar(s)

  async function confirmar(conFirma) {
    if (conFirma && pad.estaVacia())
      return setError(
        aprobar
          ? 'Falta tu firma: dibújala en el recuadro. Si prefieres no firmar, toca «Aprobar sin firmar».'
          : 'Falta tu firma: dibújala en el recuadro.',
      )
    const firma = conFirma ? { firma: pad.imagen() } : {}
    const ok = await enviar(
      () =>
        api.post(`/solicitudes/${base.id}/${aprobar ? 'aprobar-revision' : 'firmar'}/`, {
          version: base.version,
          ...firma,
        }),
      (r) => quedo(`La solicitud ${s.numero_mostrado}`, r.estado_nombre, sigueSolicitud(r, { id: user.id })),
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
        <div>
          <h2>{aprobar ? 'Aprobar la revisión' : 'Firmar la autorización'}</h2>
          <p className="muted">
            Solicitud {s.numero_mostrado} · la firma queda a nombre de {user.nombre || user.username}.
          </p>
        </div>
        <RecuadroFirma pad={pad} />
        {aprobar ? (
          <ul className="lista-simple">
            <li>
              <strong>Aprobar y firmar:</strong> {opciones.firmar}
            </li>
            <li>
              <strong>Aprobar sin firmar:</strong> {opciones.sinFirmar}
            </li>
          </ul>
        ) : (
          <p>Al firmar, la solicitud pasa a almacén y se le avisa.</p>
        )}
        {bloqueado ? (
          <AvisoCambio base={base} s={s} accion="aprobar ni firmar" onVerActual={verActual} />
        ) : (
          <Fallo texto={error} />
        )}
        <div className="fila-botones">
          <button type="button" className="btn btn-sec" onClick={pad.limpiar} disabled={enviando}>
            Limpiar firma
          </button>
          <button type="button" className="btn btn-sec" onClick={onCerrar} disabled={enviando}>
            Cancelar
          </button>
          {aprobar && (
            <button
              type="button"
              className="btn btn-sec"
              onClick={() => confirmar(false)}
              disabled={enviando || bloqueado}
            >
              Aprobar sin firmar
            </button>
          )}
          <button
            type="button"
            className="btn btn-pri"
            onClick={() => confirmar(true)}
            disabled={enviando || bloqueado}
          >
            {enviando ? 'Guardando…' : aprobar ? 'Aprobar y firmar' : 'Firmar y autorizar'}
          </button>
        </div>
      </div>
    </Dialogo>
  )
}

function DialogoCliente({ s, onCerrar, onHecho, onRecargar }) {
  const { user } = useApp()
  const [nota, setNota] = useState('')
  const { enviar, enviando, error, conflicto, listo } = useEnviar(onHecho)
  const { base, cambio } = useBase(s)
  const bloqueado = (cambio || conflicto) && !listo
  const verActual = () => {
    onCerrar()
    onRecargar()
  }
  async function confirmar() {
    const ok = await enviar(
      () => api.post(`/solicitudes/${base.id}/aprobacion-cliente/`, { nota: nota.trim(), version: base.version }),
      (r) => quedo(`La solicitud ${s.numero_mostrado}`, r.estado_nombre, sigueSolicitud(r, { id: user.id })),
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
        {bloqueado ? (
          <AvisoCambio base={base} s={s} accion="marcar la aprobación del cliente" onVerActual={verActual} />
        ) : (
          <Fallo texto={error} />
        )}
        <div className="fila-botones">
          <button type="button" className="btn btn-sec" onClick={onCerrar} disabled={enviando}>
            Cancelar
          </button>
          <button type="button" className="btn btn-pri" onClick={confirmar} disabled={enviando || bloqueado}>
            {enviando ? 'Guardando…' : 'Marcar aprobada'}
          </button>
        </div>
      </div>
    </Dialogo>
  )
}

// ---------------------------------------------------------------- cancelar (#36, D7)

function DialogoCancelar({ s, onCerrar, onHecho, onRecargar }) {
  const [motivo, setMotivo] = useState('')
  const { enviar, enviando, error, setError, conflicto, listo } = useEnviar(onHecho)
  const { base, cambio } = useBase(s)
  const bloqueado = (cambio || conflicto) && !listo
  const verActual = () => {
    onCerrar()
    onRecargar()
  }
  async function confirmar() {
    if (!motivo.trim()) return setError('Escribe el motivo de la cancelación.')
    const ok = await enviar(
      () => api.post(`/solicitudes/${base.id}/cancelar/`, { motivo: motivo.trim(), version: base.version }),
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
        {bloqueado ? (
          <AvisoCambio base={base} s={s} accion="cancelar" onVerActual={verActual} />
        ) : (
          <Fallo texto={error} />
        )}
        <div className="fila-botones">
          <button type="button" className="btn btn-sec" onClick={onCerrar} disabled={enviando}>
            Volver
          </button>
          <button type="button" className="btn btn-bad" onClick={confirmar} disabled={enviando || bloqueado}>
            {enviando ? 'Cancelando…' : 'Cancelar la solicitud'}
          </button>
        </div>
      </div>
    </Dialogo>
  )
}

// ---------------------------------------------------------------- botones

export function AccionesRevision({ s, onHecho, onModificar, onRecargar, editando = false }) {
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
      <p>{explicaBotones(s)}</p>
      {!online && (
        <p className="ayuda" role="status">
          Sin conexión: revisar, devolver, firmar y cancelar necesitan señal.
        </p>
      )}
      {editando && (
        <p className="ayuda" role="status">
          Guarda o descarta los cambios antes de aprobar, devolver o cancelar.
        </p>
      )}
      <div className="fila-botones">
        {revisar && (
          <>
            <button type="button" className="btn btn-sec" onClick={onModificar} disabled={!online || editando}>
              Modificar
            </button>
            <button
              type="button"
              className="btn btn-sec"
              onClick={() => setAbierto('devolver')}
              disabled={!online || editando}
            >
              Devolver para corrección
            </button>
            <button
              type="button"
              className="btn btn-pri"
              onClick={() => setAbierto('aprobar')}
              disabled={!online || editando}
            >
              Aprobar
            </button>
          </>
        )}
        {a.includes('aprobacion_cliente') && (
          <button
            type="button"
            className="btn btn-pri"
            onClick={() => setAbierto('cliente')}
            disabled={!online || editando}
          >
            Marcar aprobación del cliente
          </button>
        )}
        {a.includes('firmar') && (
          <button
            type="button"
            className="btn btn-pri"
            onClick={() => setAbierto('firmar')}
            disabled={!online || editando}
          >
            Firmar autorización
          </button>
        )}
        {cancelar && (
          <button
            type="button"
            className="btn btn-sec txt-bad"
            onClick={() => setAbierto('cancelar')}
            disabled={!online || editando}
          >
            Cancelar solicitud
          </button>
        )}
      </div>
      {abierto === 'devolver' && <DialogoDevolver s={s} onCerrar={cerrar} onHecho={onHecho} onRecargar={onRecargar} />}
      {abierto === 'aprobar' && (
        <DialogoFirma s={s} modo="aprobar" onCerrar={cerrar} onHecho={onHecho} onRecargar={onRecargar} />
      )}
      {abierto === 'firmar' && (
        <DialogoFirma s={s} modo="firmar" onCerrar={cerrar} onHecho={onHecho} onRecargar={onRecargar} />
      )}
      {abierto === 'cliente' && <DialogoCliente s={s} onCerrar={cerrar} onHecho={onHecho} onRecargar={onRecargar} />}
      {abierto === 'cancelar' && <DialogoCancelar s={s} onCerrar={cerrar} onHecho={onHecho} onRecargar={onRecargar} />}
    </section>
  )
}

// ---------------------------------------------------------------- modificar (#34)

// `copia` (AUD-129): lo cambiado y sin guardar queda en el celular, con la solicitud sobre la que se cambió. Al volver se
// sigue sobre esa: si otra persona la cambió, salen el aviso y la comparación de siempre
export function EditarRevision({ s, copia, onHecho, onCancelar }) {
  const { maestros, online, avisar } = useApp()
  const catalogo = maestros.catalogo || []
  // Lo que se vio al empezar a editar: su versión es la que se manda (AUD-15) y sirve para saber qué cambió cada uno
  const [retomado, setRetomado] = useState(copia?.valor)
  const [base, setBase] = useState(retomado?.base ?? s)
  const [form, setForm] = useState(() => retomado?.form ?? desdeApi(s, catalogo))
  const [actividades, setActividades] = useState(() => retomado?.actividades ?? (s.actividades || []).join('\n'))
  const [vez, setVez] = useState(0) // al empezar de nuevo, los campos también empiezan de cero
  const [choque, setChoque] = useState(null) // { actual, otros }
  const [enviando, setEnviando] = useState(false)
  const [error, setError] = useState('')
  const pantalla = useRef(null)
  const elementos = useRef(null) // para saber si quedó un elemento a medias (AUD-127)
  const vivo = useRef(true)
  useEffect(
    () => () => {
      vivo.current = false
    },
    [],
  )
  const cambiar = (c) => setForm((f) => ({ ...f, ...c }))
  const cambioEnVivo = s.id === base.id && s.version > base.version && !choque

  const datosDe = (f, acts) => {
    const todo = aPayload({ ...f, actividades: acts.split('\n') })
    return Object.fromEntries(CAMPOS_REVISION.map((k) => [k, todo[k]]))
  }
  const datosApi = (x) => datosDe(desdeApi(x, catalogo), (x.actividades || []).join('\n'))

  useEffect(() => {
    if (!copia) return
    if (camposCambiados(datosApi(base), datosDe(form, actividades)).length) copia.guardar({ base, form, actividades })
    else copia.borrar()
  }, [copia, base, form, actividades]) // eslint-disable-line react-hooks/exhaustive-deps

  function empezarDeNuevo() {
    setRetomado(null)
    setBase(s)
    setForm(desdeApi(s, catalogo))
    setActividades((s.actividades || []).join('\n'))
    setError('')
    setVez((n) => n + 1)
  }

  async function guardar() {
    const malo = numeroPorCorregir(pantalla.current)
    if (malo) return setError(malo)
    if (elementos.current?.revisar()) return setError('')
    if (!form.elementos.length) return setError('Debe quedar al menos un elemento.')
    if (!form.fecha_requerida) return setError('Falta la fecha requerida.')
    setEnviando(true)
    setError('')
    try {
      const r = await api.patch(`/solicitudes/${base.id}/`, { ...datosDe(form, actividades), version: base.version })
      avisar('Cambios guardados. Quedan en la bitácora con el valor anterior y el nuevo.', 'ok')
      onHecho(r)
    } catch (e) {
      if (!vivo.current) return
      if (esConflicto(e)) await conflicto()
      else setError(mensajeError(e))
    } finally {
      if (vivo.current) setEnviando(false)
    }
  }

  // Otra persona guardó antes (AUD-20): nada se pierde ni se sobrescribe sin que la persona lo decida
  async function conflicto() {
    setError('')
    let actual
    try {
      actual = await api.get(`/solicitudes/${base.id}/`)
    } catch (e) {
      return setError(mensajeError(e))
    }
    // Solo se guarda la versión actual y lo que cambió la otra persona. Lo mío se calcula siempre con el formulario
    // de ese momento (AUD-32): la persona puede seguir editando después de ver el aviso
    setChoque({ actual, otros: camposCambiados(datosApi(base), datosApi(actual)) })
  }
  const mios = choque ? camposCambiados(datosApi(base), datosDe(form, actividades)) : []
  const ambos = choque ? mios.filter((c) => choque.otros.includes(c)) : []

  // Sobre la versión actual pone solo lo que esta persona cambió; luego ella revisa y guarda (no es automático)
  function llevarMisCambios() {
    const { actual } = choque
    const nuevo = desdeApi(actual, catalogo)
    for (const c of mios) if (c !== 'actividades') nuevo[c] = form[c]
    setForm(nuevo)
    if (!mios.includes('actividades')) setActividades((actual.actividades || []).join('\n'))
    setBase(actual)
    setChoque(null)
  }

  return (
    <div className="stack" ref={pantalla} key={vez}>
      {retomado && !choque && <AvisoAMedias onSeguir={() => setRetomado(null)} onEmpezar={empezarDeNuevo} />}
      {cambioEnVivo && (
        <p className="msg-error" role="alert">
          <Icono n="alerta" size={18} />
          Otra persona cambió esta solicitud mientras editabas (versión {base.version} → {s.version}). Tus cambios
          siguen aquí; al guardar vas a poder compararlos con la versión actual.
        </p>
      )}
      {choque && (
        <section className="card stack-sm" role="alert" aria-labelledby="choque-titulo">
          <h2 id="choque-titulo">No se guardó: otra persona cambió la solicitud antes</h2>
          <p>
            Versión que tenías: {base.version}. Versión actual: {choque.actual.version} ({choque.actual.estado_nombre}).
          </p>
          <p>
            <strong>Tú cambiaste:</strong> {mios.map((c) => NOMBRES_CAMPO[c] || c).join(', ') || 'nada'}.{' '}
            <strong>La otra persona cambió:</strong>{' '}
            {choque.otros.map((c) => NOMBRES_CAMPO[c] || c).join(', ') || 'otros datos o el estado'}.
          </p>
          {ambos.length > 0 && (
            <p className="msg-error">
              Los dos cambiaron: {ambos.map((c) => NOMBRES_CAMPO[c] || c).join(', ')}. Si llevas tus cambios, tu valor
              reemplaza el de la otra persona en esos campos.
            </p>
          )}
          <div className="fila-botones">
            <button type="button" className="btn btn-sec" onClick={() => onHecho(null)}>
              Descartar mis cambios y ver la versión actual
            </button>
            {choque.actual.estado === 'EN_REVISION' && choque.actual.acciones?.includes('editar') && (
              <button type="button" className="btn btn-pri" onClick={llevarMisCambios}>
                Llevar mis cambios a la versión actual
              </button>
            )}
          </div>
          {choque.actual.estado !== 'EN_REVISION' && (
            <p className="ayuda">Ya no está en revisión: tus cambios no se pueden guardar.</p>
          )}
        </section>
      )}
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
      <Elementos form={form} cambiar={cambiar} catalogo={catalogo} control={elementos} />
      <InfoOperativa form={form} cambiar={cambiar} />
      <Fallo texto={error} />
      <div className="fila-botones">
        <button type="button" className="btn btn-sec" onClick={onCancelar} disabled={enviando}>
          Descartar cambios
        </button>
        <button type="button" className="btn btn-pri" onClick={guardar} disabled={enviando || !online || !!choque}>
          {enviando ? 'Guardando…' : 'Guardar cambios'}
        </button>
      </div>
    </div>
  )
}

// ---------------------------------------------------------------- firmas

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
