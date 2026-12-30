import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, usarCopiaLocal } from '../api.js'
import Icono from '../componentes/Icono.jsx'
import { useConsultaVigente } from '../consultaVigente.js'
import { useApp } from '../contexto.jsx'
import { paginaSiguiente, useALaVista } from '../vivo/paginas.js'
import { CADA_LISTA, useAviso } from '../vivo/useAviso.js'
import { guardarParaSinSenal } from '../solicitudes/detalle.js'
import { leerEnCurso } from '../solicitudes/formulario.js'
import { guardarEnLista, leerLista } from '../solicitudes/lista.js'
import { marcaSesion } from '../sinconexion/almacen.js'
import { CAIDAS } from '../sinconexion/cola.js'
import { coincide } from '../formato.js'
import { fmtFecha } from '../util.js'
import Estado from '../componentes/Estado.jsx'
import Tabla from '../componentes/Tabla.jsx'
import { useFiltrosUrl } from '../useFiltrosUrl.js'

const COLUMNAS = [['Número', 'numero'], ['Proyecto'], ['Estado', 'estado'], ['Creada'], ['', 'acciones']]

const EDITABLES = ['EN_ELABORACION', 'DEVUELTA']
// #170: el estado se elige por grupos que entiende quien pide. Sin señal se filtra la copia del celular (D11)
const ESTADOS = [
  ['', 'Todas'],
  ['EN_ELABORACION,DEVUELTA', 'Por terminar o corregir'],
  ['DEVUELTA', 'Devueltas para corregir'],
  ['EN_ELABORACION', 'Borradores'],
  ['EN_REVISION,PENDIENTE_APROBACION_CLIENTE,PENDIENTE_AUTORIZACION', 'En revisión o por autorizar'],
  ['AUTORIZADA,EN_PROCESO_DESPACHO', 'Autorizadas o en despacho'],
  ['REMISIONADA', 'Remisionadas'],
  ['CANCELADA', 'Canceladas'],
]
const VACIO = { numero: '', estado: '' } // viven en la dirección (AUD-105)

// Mis solicitudes (#31, #32): las del servidor, lo que está en la cola sin enviar y la que se está llenando.
// Búsqueda por número. Sin respuesta del servidor se ve todo lo descargado en este celular (todas las páginas y
// búsquedas, AUD-17), y las que se pueden corregir (borradores y devueltas) se abren porque su detalle se guarda al
// descargarlas. Solo vale la respuesta de la última búsqueda (AUD-18). Un 403 o 404 no muestran la copia (AUD-21).
export default function MisSolicitudes() {
  const { user, online, cola, version } = useApp()
  const nav = useNavigate()
  const [lista, setLista] = useState(null)
  const [siguiente, setSiguiente] = useState(null)
  const [deCopia, setDeCopia] = useState(false)
  const [enCurso, setEnCurso] = useState(null)
  const [{ numero, estado }, setF] = useFiltrosUrl(VACIO)
  const [error, setError] = useState('')
  const consulta = useConsultaVigente()
  const vista = useALaVista(lista)

  // Guarda lo descargado (lista + detalle de las corregibles) con la marca de la sesión tomada antes de pedirlo
  const guardar = useCallback(
    async (resultados, marca) => {
      await guardarEnLista(user.id, resultados, marca).catch(() => null)
      guardarParaSinSenal(
        user.id,
        resultados.filter((s) => EDITABLES.includes(s.estado)),
        marca, // AUD-33: la misma marca de cuando se pidió la lista
      )
    },
    [user.id],
  )

  // `enVivo`: llegó un aviso; se vuelve a pedir todo lo que ya estaba a la vista (AUD-139)
  const cargar = useCallback(
    async (enVivo = false) => {
      const turno = consulta.nueva()
      const local = await leerEnCurso(user.id)
      if (!consulta.vigente(turno)) return
      setEnCurso(local && !local.enviada ? local : null) // una copia ya enviada no cuenta (AUD-11)
      const buscado = numero.trim()
      const p = new URLSearchParams({ mias: '1' })
      if (buscado) p.set('numero', buscado)
      if (estado) p.set('estado', estado)
      const marca = await marcaSesion()
      try {
        const r = await (enVivo ? vista.refrescar('/solicitudes/?' + p) : api.get('/solicitudes/?' + p))
        if (!consulta.vigente(turno)) return // llegó tarde: ya se buscó otra cosa
        setLista(r.results)
        setSiguiente(r.next)
        setDeCopia(false)
        setError('')
        guardar(r.results, marca) // una búsqueda suma a la copia, no la reemplaza
      } catch (e) {
        if (!consulta.vigente(turno)) return
        if (!usarCopiaLocal(e)) {
          // El servidor respondió que no (permiso, sesión…): no se muestra una copia que lo contradiga
          setLista([])
          setSiguiente(null)
          setDeCopia(false)
          setError(e.message)
          return
        }
        const copia = await leerLista(user.id)
        if (!consulta.vigente(turno)) return
        const estados = estado ? estado.split(',') : null
        setLista(
          copia.filter(
            (s) => (!buscado || coincide(s.numero_mostrado, buscado)) && (!estados || estados.includes(s.estado)),
          ),
        )
        setSiguiente(null)
        setDeCopia(true)
        setError('')
      }
    },
    [user.id, numero, estado, consulta, guardar, vista],
  )

  useEffect(() => {
    const t = setTimeout(() => cargar(), numero ? 300 : 0)
    return () => clearTimeout(t)
  }, [cargar, online, version, numero])

  // Al llegar un aviso de alguna solicitud suya (#66), se vuelve a pedir la lista
  useAviso(['solicitud.'], () => cargar(true), CADA_LISTA)

  async function masResultados() {
    vista.pideMas()
    const turno = consulta.actual()
    const marca = await marcaSesion()
    try {
      const r = await paginaSiguiente(siguiente)
      if (!consulta.vigente(turno)) return // cambió la búsqueda mientras tanto
      setLista((l) => {
        const ya = new Set(l.map((s) => s.id))
        return [...l, ...r.results.filter((s) => !ya.has(s.id))]
      })
      setSiguiente(r.next)
      guardar(r.results, marca) // también queda para verla sin señal (AUD-17)
    } catch (e) {
      if (consulta.vigente(turno)) setError(usarCopiaLocal(e) ? 'Sin señal: no se pudieron traer más.' : e.message)
    }
  }

  const enCola = cola.filter((a) => a.tipo?.startsWith('solicitud.'))
  const caidas = enCola.filter((a) => CAIDAS.includes(a.estado))
  const esperando = enCola.filter((a) => !CAIDAS.includes(a.estado))

  return (
    <div className="stack">
      <div className="cab-pagina fila-entre">
        <h1>Mis solicitudes</h1>
        <Link className="btn btn-pri" to="/solicitudes/nueva">
          <Icono n="mas" size={18} /> {enCurso ? 'Seguir llenando' : 'Nueva solicitud'}
        </Link>
      </div>
      {enCurso && (
        <p className="ayuda">
          Llenando en este celular: {enCurso.numero || `Provisional ${enCurso.id.slice(0, 6)}`}
          {enCurso.sinGuardar ? ' (con cambios sin guardar)' : ''}.
        </p>
      )}
      {enCola.length > 0 && (
        <section className="card stack-sm" aria-label="En la cola">
          {caidas.length > 0 && <h2>No se pudo enviar</h2>}
          {caidas.map((a) => (
            <p key={a.id} className="msg-error">
              {a.resumen} · {a.estado === 'bloqueada' ? 'Detenida' : 'No se pudo guardar'}: {a.error}
            </p>
          ))}
          {esperando.length > 0 && <h2>Esperando señal</h2>}
          {esperando.map((a) => (
            <p key={a.id} className="muted">
              {a.resumen} · Pendiente
            </p>
          ))}
          <Link to="/pendientes">Ver Pendientes</Link>
        </section>
      )}
      <div className="filtros">
        <label>
          Buscar por número
          <input
            type="search"
            placeholder="SOL-…"
            value={numero}
            onChange={(e) => setF({ estado, numero: e.target.value })}
          />
        </label>
        <label>
          Estado
          <select value={estado} onChange={(e) => setF({ numero, estado: e.target.value })}>
            {ESTADOS.map(([v, t]) => (
              <option key={t} value={v}>
                {t}
              </option>
            ))}
          </select>
        </label>
      </div>
      {deCopia && <p className="ayuda">El sistema no responde: esto es lo descargado en este celular.</p>}
      {error && (
        <p className="msg-error" role="alert">
          <Icono n="alerta" size={18} />
          {error}
        </p>
      )}
      {lista === null ? (
        <p className="muted">Cargando…</p>
      ) : lista.length === 0 ? (
        <p className="muted">
          {numero.trim() || estado
            ? 'No hay solicitudes con esos filtros.'
            : 'Todavía no tienes solicitudes guardadas.'}
        </p>
      ) : (
        <Tabla etiqueta="Solicitudes" columnas={COLUMNAS}>
          {lista.map((s) => (
            <tr key={s.id}>
              <td>
                <Link to={`/solicitudes/${s.id}`}>{s.numero_mostrado}</Link>
              </td>
              <td>{s.proyecto_nombre || '—'}</td>
              <td>
                <Estado estado={s.estado} nombre={s.estado_nombre} />
              </td>
              <td>{fmtFecha(s.creada_en)}</td>
              <td>
                <button type="button" className="btn btn-sec" onClick={() => nav(`/solicitudes/${s.id}`)}>
                  {s.estado === 'DEVUELTA' ? 'Ver y corregir' : 'Ver'}
                </button>
              </td>
            </tr>
          ))}
        </Tabla>
      )}
      {siguiente && !deCopia && (
        <button type="button" className="btn btn-sec" onClick={masResultados}>
          Ver más
        </button>
      )}
    </div>
  )
}
