import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api.js'
import Icono from '../componentes/Icono.jsx'
import { useApp } from '../contexto.jsx'
import { useAviso } from '../vivo/useAviso.js'
import { guardarParaSinSenal } from '../solicitudes/detalle.js'
import { leerEnCurso } from '../solicitudes/formulario.js'
import { guardarDato, leerDato } from '../sinconexion/almacen.js'
import { coincide } from '../formato.js'
import { fmtFecha } from '../util.js'

const EDITABLES = ['EN_ELABORACION', 'DEVUELTA']

// Mis solicitudes (#31, #32): las del servidor, lo que está en la cola sin enviar y la que se está llenando.
// Búsqueda por número. Sin señal se ve la última lista descargada en este celular, y las que se pueden corregir
// (borradores y devueltas) se pueden abrir porque su detalle se guarda al cargar la lista con señal.
export default function MisSolicitudes() {
  const { user, online, cola, version } = useApp()
  const nav = useNavigate()
  const [lista, setLista] = useState(null)
  const [siguiente, setSiguiente] = useState(null)
  const [deCopia, setDeCopia] = useState(false)
  const [enCurso, setEnCurso] = useState(null)
  const [numero, setNumero] = useState('')
  const clave = `mis_solicitudes_${user.id}`

  const cargar = useCallback(async () => {
    const local = await leerEnCurso(user.id)
    setEnCurso(local && !local.enviada ? local : null) // una copia ya enviada no cuenta (AUD-11)
    const p = new URLSearchParams({ mias: '1' })
    if (numero.trim()) p.set('numero', numero.trim())
    try {
      const r = await api.get('/solicitudes/?' + p)
      setLista(r.results)
      setSiguiente(r.next)
      setDeCopia(false)
      if (!numero.trim()) {
        guardarDato(clave, r.results).catch(() => {})
        // Las que se pueden corregir quedan guardadas para abrirlas sin señal
        guardarParaSinSenal(
          user.id,
          r.results.filter((s) => EDITABLES.includes(s.estado)).map((s) => s.id),
        )
      }
    } catch {
      const copia = (await leerDato(clave).catch(() => null)) || []
      setLista(numero.trim() ? copia.filter((s) => coincide(s.numero_mostrado, numero)) : copia)
      setSiguiente(null)
      setDeCopia(true)
    }
  }, [user.id, clave, numero])

  useEffect(() => {
    const t = setTimeout(cargar, numero ? 300 : 0)
    return () => clearTimeout(t)
  }, [cargar, online, version, numero])

  // Al llegar un aviso de alguna solicitud suya (#66), se vuelve a pedir la lista
  useAviso(['solicitud.'], () => cargar())

  async function masResultados() {
    try {
      const r = await api.get(siguiente.replace(/^.*\/api/, ''))
      setLista((l) => [...l, ...r.results])
      setSiguiente(r.next)
    } catch {
      /* sin señal */
    }
  }

  const enCola = cola.filter((a) => a.tipo?.startsWith('solicitud.'))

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
          <h2>Esperando señal</h2>
          {enCola.map((a) => (
            <p key={a.id} className={a.estado === 'rechazada' ? 'msg-error' : 'muted'}>
              {a.resumen} · {a.estado === 'rechazada' ? `Rechazada: ${a.error}` : 'Pendiente'}
            </p>
          ))}
          <Link to="/pendientes">Ver Pendientes</Link>
        </section>
      )}
      <input
        type="search"
        aria-label="Buscar por número"
        placeholder="Buscar por número (SOL-…)"
        value={numero}
        onChange={(e) => setNumero(e.target.value)}
      />
      {deCopia && <p className="ayuda">Sin señal: esta es la última lista descargada en este celular.</p>}
      {lista === null ? (
        <p className="muted">Cargando…</p>
      ) : lista.length === 0 ? (
        <p className="muted">
          {numero.trim() ? 'No hay solicitudes con ese número.' : 'Todavía no tienes solicitudes guardadas.'}
        </p>
      ) : (
        <div className="tabla-scroll" role="region" aria-label="Solicitudes" tabIndex={0}>
          <table className="tabla">
            <thead>
              <tr>
                <th>Número</th>
                <th>Proyecto</th>
                <th>Estado</th>
                <th>Creada</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {lista.map((s) => (
                <tr key={s.id}>
                  <td>
                    <Link to={`/solicitudes/${s.id}`}>{s.numero_mostrado}</Link>
                  </td>
                  <td>{s.proyecto_nombre || '—'}</td>
                  <td>
                    <span className={`pill ${s.estado === 'DEVUELTA' ? 'pill-bad' : 'pill-gray'}`}>
                      {s.estado_nombre}
                    </span>
                  </td>
                  <td>{fmtFecha(s.creada_en)}</td>
                  <td>
                    <button type="button" className="btn btn-sec" onClick={() => nav(`/solicitudes/${s.id}`)}>
                      {s.estado === 'DEVUELTA' ? 'Ver y corregir' : 'Ver'}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {siguiente && !deCopia && (
        <button type="button" className="btn btn-sec" onClick={masResultados}>
          Ver más
        </button>
      )}
    </div>
  )
}
