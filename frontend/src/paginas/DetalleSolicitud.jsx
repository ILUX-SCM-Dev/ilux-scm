import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { descargar } from '../api.js'
import HistorialCambios from '../componentes/HistorialCambios.jsx'
import Icono from '../componentes/Icono.jsx'
import MotivoDevolucion from '../componentes/MotivoDevolucion.jsx'
import DespachosDeSolicitud from '../despacho/DespachosDeSolicitud.jsx'
import { useConsultaVigente } from '../consultaVigente.js'
import { useApp } from '../contexto.jsx'
import { conMiles, formatearDecimal, formatearEntero } from '../formato.js'
import { guardarDetalle, obtenerDetalle } from '../solicitudes/detalle.js'
import { marcaSesion } from '../sinconexion/almacen.js'
import { useAMedias } from '../sinconexion/useAMedias.js'
import { desdeApi, guardarEnCurso, leerEnCurso, TIPOS_SOLICITUD } from '../solicitudes/formulario.js'
import { AccionesRevision, EditarRevision, ImagenFirma } from '../solicitudes/Revision.jsx'
import { etiquetaUnidad, fmtDia, fmtFecha } from '../util.js'
import { useAviso } from '../vivo/useAviso.js'
import Estado from '../componentes/Estado.jsx'
import QueSigue from '../componentes/QueSigue.jsx'
import { sigueSolicitud } from '../queSigue.js'
import Tabla from '../componentes/Tabla.jsx'

const COLUMNAS = [
  ['#', 'oculto'],
  ['Código', 'corto'],
  ['Elemento', 'nombre'],
  ['Unidad', 'unidad'],
  ['Cantidad', 'cantidad'],
]

function Dato({ t, destacado, children }) {
  return (
    <div>
      <dt>{t}</dt>
      <dd className={destacado ? 'campo-destacado' : undefined}>{children}</dd>
    </div>
  )
}

const siNo = (v) => (v === true ? 'Sí' : v === false ? 'No' : '—')
const HORARIO = { DIURNO: 'Diurno', NOCTURNO: 'Nocturno' }

// Detalle de solicitud (#32 para el operativo, #33 para la líder, el director y el administrador). La líder la
// revisa aquí: modifica, devuelve o aprueba (#34), y la líder o el director firman la autorización (#35). La API
// decide qué se ve y qué botones hay: sin la firma (D1) para quien no debe verla. Sin señal se muestra la última
// copia guardada en el celular y las acciones de revisión quedan deshabilitadas (D11).
export default function DetalleSolicitud() {
  const { id } = useParams()
  const { user, maestros, avisar, puede, online } = useApp()
  const nav = useNavigate()
  const [s, setS] = useState(null)
  const [deCopia, setDeCopia] = useState(false)
  const [error, setError] = useState('')
  const [modificando, setModificando] = useState(false)
  const copia = useAMedias(`revisar_${id}`) // AUD-129: lo que se estaba modificando en la revisión
  const consulta = useConsultaVigente()
  const actual = useRef(null) // la versión que se está mostrando

  // AUD-15/19: una respuesta vieja (otra consulta empezó después, o trae una versión menor) no reemplaza lo que se ve
  const mostrar = useCallback((datos, copia) => {
    const ya = actual.current
    if (ya && ya.id === datos.id && !copia && ya.version > datos.version) return
    actual.current = datos
    setS(datos)
    setDeCopia(copia)
  }, [])

  const cargar = useCallback(async () => {
    const turno = consulta.nueva()
    try {
      const r = await obtenerDetalle(user.id, id)
      if (!consulta.vigente(turno)) return
      mostrar(r.datos, r.deCopia)
      setError('')
    } catch (e) {
      if (!consulta.vigente(turno)) return
      setError(e.status === 0 ? 'Sin señal y sin una copia de esta solicitud en el celular.' : e.message)
    }
  }, [user.id, id, consulta, mostrar])

  useEffect(() => {
    cargar()
  }, [cargar])
  // Cambió de estado en otro lado (la líder la devolvió, se autorizó…): se vuelve a pedir (#66)
  useAviso(['solicitud.'], (m) => (m.tipo === 'reconexion' || m.id === id) && cargar())

  // Quedaron cambios sin guardar: se abre donde iba. Si ya no se puede modificar, no sirven. Una copia sin señal no
  // dice qué se puede hacer ahora: se espera a la del servidor
  useEffect(() => {
    if (!copia?.valor || !s || deCopia || s.id !== id) return
    if (s.estado === 'EN_REVISION' && s.acciones?.includes('editar')) setModificando(true)
    else copia.borrar()
  }, [copia, s, deCopia, id])
  const cerrarModificar = () => {
    copia?.borrar()
    setModificando(false)
  }

  // Respuesta de una acción de revisión: la solicitud nueva, o null si la persona eligió ver la versión actual
  // AUD-33: la marca se toma al abrir la pantalla; si se cerró sesión mientras se confirmaba, no se escribe
  const marcaAlAbrir = useRef(null)
  useEffect(() => {
    marcaSesion()
      .then((m) => (marcaAlAbrir.current = m))
      .catch(() => {})
  }, [])
  async function hecho(r) {
    cerrarModificar()
    if (r) {
      mostrar(r, false)
      if (marcaAlAbrir.current) guardarDetalle(user.id, r, marcaAlAbrir.current).catch(() => {})
    } else cargar()
  }

  async function bajar(tipo) {
    try {
      await descargar(`/solicitudes/${s.id}/${tipo}/`, `Solicitud_${s.numero}.${tipo === 'pdf' ? 'pdf' : 'xlsx'}`)
    } catch (e) {
      avisar(e.sinConexion ? 'Sin conexión: para el documento necesitas señal.' : e.message, 'error')
    }
  }

  async function corregir() {
    const actual = await leerEnCurso(user.id)
    if (actual && actual.id !== s.id && actual.sinGuardar && !actual.enviada) {
      if (!window.confirm('Tienes otra solicitud con cambios sin guardar. ¿Reemplazarla por esta?')) return
    }
    try {
      if (!(actual && actual.id === s.id && !actual.enviada)) {
        await guardarEnCurso(user.id, desdeApi(s, maestros.catalogo || []))
      }
      nav('/solicitudes/nueva')
    } catch (e) {
      avisar(e.message, 'error')
    }
  }

  if (error)
    return (
      <div className="stack">
        <p className="msg-error" role="alert">
          <Icono n="alerta" size={18} />
          {error}
        </p>
        <Link to={-1}>Volver</Link>
      </div>
    )
  if (!s) return <p className="muted">Cargando…</p>

  const editable = s.acciones?.includes('editar') && s.solicitante === user.id
  const tipos = TIPOS_SOLICITUD.filter(([k]) => s[k]).map(([, t]) => t)
  return (
    <div className="stack letra-16">
      <div className="cab-pagina fila-entre">
        <div>
          <h1>Solicitud {s.numero_mostrado}</h1>
          <p className="muted">
            <Estado estado={s.estado} nombre={s.estado_nombre} />{' '}
            {s.tipo_cotizacion && <span className="pill pill-amber">Cotización</span>} Creada {fmtFecha(s.creada_en)}
            {s.enviada_en ? ` · enviada ${fmtFecha(s.enviada_en)}` : ''}
          </p>
        </div>
        <div className="fila-botones">
          {/* Se generan al pedirlos y no se guardan (#37, D25): necesitan señal y el número oficial */}
          {s.numero && (
            <>
              <button type="button" className="btn btn-sec" onClick={() => bajar('pdf')} disabled={!online}>
                <Icono n="pdf" size={18} /> PDF de la solicitud
              </button>
              <button type="button" className="btn btn-sec" onClick={() => bajar('excel')} disabled={!online}>
                <Icono n="excel" size={18} /> Excel de la solicitud
              </button>
            </>
          )}
          {editable && (
            <button type="button" className="btn btn-pri" onClick={corregir}>
              {s.estado === 'DEVUELTA' ? 'Corregir y reenviar' : 'Continuar'}
            </button>
          )}
        </div>
      </div>
      <QueSigue sigue={sigueSolicitud(s, { id: user.id, almacen: puede('remision.preparar') })} />
      {s.estado === 'DEVUELTA' && <MotivoDevolucion devoluciones={s.devoluciones} propia={s.solicitante === user.id} />}
      {/* AUD-115: las remisiones van cerca del estado; al operativo le importa cuál puede recibir */}
      <DespachosDeSolicitud s={s} onCambio={cargar} />
      <AccionesRevision
        s={s}
        onHecho={hecho}
        onRecargar={cargar}
        editando={modificando}
        onModificar={() => setModificando(true)}
      />
      {modificando && <EditarRevision s={s} copia={copia} onHecho={hecho} onCancelar={cerrarModificar} />}
      {deCopia && <p className="ayuda">Sin señal: es la última copia guardada en este celular.</p>}
      {s.estado === 'CANCELADA' && s.motivo_cancelacion && (
        <p className="msg-error" role="status">
          Cancelada: «{s.motivo_cancelacion}»
        </p>
      )}

      {!modificando && (
        <>
          <section className="card">
            <dl className="datos">
              <Dato t="Proyecto">{s.proyecto_nombre || '—'}</Dato>
              <Dato t="Cliente">{s.cliente_nombre || '—'}</Dato>
              <Dato t="Solicitante">{s.solicitante_nombre}</Dato>
              <Dato t="Fecha requerida">{s.fecha_requerida ? fmtDia(s.fecha_requerida) : '—'}</Dato>
              <Dato t="Número de servicio" destacado>
                {s.numero_servicio ? formatearEntero(s.numero_servicio) : '—'}
              </Dato>
              <Dato t="Cotización interna">{conMiles(s.numero_cotizacion_interna) || '—'}</Dato>
              <Dato t="Tipo">{tipos.join(', ') || '—'}</Dato>
            </dl>
          </section>

          <section className="card stack-sm" aria-labelledby="det-elementos">
            <h2 id="det-elementos">Elementos</h2>
            <Tabla etiqueta="Elementos" columnas={COLUMNAS}>
              {s.elementos.map((e, i) => (
                <tr key={e.id ?? i}>
                  <td>{i + 1}</td>
                  <td>{e.codigo}</td>
                  <td>{e.nombre}</td>
                  <td>{etiquetaUnidad(e.unidad)}</td>
                  <td>{formatearDecimal(Number(e.cantidad))}</td>
                </tr>
              ))}
              {!s.elementos.length && (
                <tr>
                  <td colSpan={5} className="muted">
                    Sin elementos.
                  </td>
                </tr>
              )}
            </Tabla>
          </section>

          {(s.actividades.length > 0 || s.observaciones) && (
            <section className="card stack-sm">
              {s.actividades.length > 0 && (
                <>
                  <h2>Actividades</h2>
                  <ol>
                    {s.actividades.map((a, i) => (
                      <li key={i}>{a}</li>
                    ))}
                  </ol>
                </>
              )}
              {s.observaciones && (
                <>
                  <h2>Observaciones</h2>
                  <p className="texto-libre">{s.observaciones}</p>
                </>
              )}
            </section>
          )}

          <section className="card">
            <h2>Información operativa</h2>
            <dl className="datos">
              <Dato t="Técnicos">{s.tecnicos ?? '—'}</Dato>
              <Dato t="Auxiliares">{s.auxiliares ?? '—'}</Dato>
              <Dato t="Horas">{s.horas != null ? formatearDecimal(Number(s.horas)) : '—'}</Dato>
              <Dato t="Días">{s.dias ?? '—'}</Dato>
              <Dato t="Horario">{HORARIO[s.horario] || '—'}</Dato>
              <Dato t="Vehículo de la empresa">{siNo(s.vehiculo_empresa)}</Dato>
              <Dato t="Viáticos">{siNo(s.viaticos)}</Dato>
            </dl>
          </section>
        </>
      )}

      {(s.autorizaciones?.length > 0 || s.aprobacion_cliente || s.devoluciones?.length > 0) && (
        <section className="card stack-sm">
          <h2>Historial</h2>
          <ul className="historial">
            {s.devoluciones.map((d, i) => (
              <li key={`d${i}`}>
                {fmtFecha(d.fecha)} · Devuelta por {d.por_nombre}: «{d.comentario}»
              </li>
            ))}
            {s.aprobacion_cliente && (
              <li>
                {fmtFecha(s.aprobacion_cliente.fecha)} · Cotización aprobada por el cliente, marcada por{' '}
                {s.aprobacion_cliente.marcada_por_nombre}
                {s.aprobacion_cliente.nota ? `: «${s.aprobacion_cliente.nota}»` : ''}
              </li>
            )}
            {s.autorizaciones.map((a, i) => (
              <li key={`a${i}`}>
                {fmtFecha(a.fecha)} · Firmada por {a.usuario_nombre} ({a.tipo_nombre})
                {a.firma_url && <ImagenFirma url={a.firma_url} nombre={a.usuario_nombre} />}
              </li>
            ))}
          </ul>
        </section>
      )}
      {puede('bitacora.ver') && <HistorialCambios ruta={`/solicitudes/${s.id}/historial/`} version={s.version} />}
    </div>
  )
}
