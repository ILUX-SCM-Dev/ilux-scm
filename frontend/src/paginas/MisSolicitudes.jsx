import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api.js'
import Icono from '../componentes/Icono.jsx'
import { useApp } from '../contexto.jsx'
import { desdeApi, guardarEnCurso, leerEnCurso } from '../solicitudes/formulario.js'
import { guardarDato, leerDato } from '../sinconexion/almacen.js'
import { fmtFecha } from '../util.js'

const EDITABLES = ['EN_ELABORACION', 'DEVUELTA']

// Mis solicitudes (#31): las del servidor, lo que está en la cola sin enviar y la que se está llenando.
// Sin señal se ve la última lista descargada en este celular.
export default function MisSolicitudes() {
  const { user, maestros, online, cola, avisar, version } = useApp()
  const nav = useNavigate()
  const [lista, setLista] = useState(null)
  const [deCopia, setDeCopia] = useState(false)
  const [enCurso, setEnCurso] = useState(null)
  const clave = `mis_solicitudes_${user.id}`

  const cargar = useCallback(async () => {
    setEnCurso(await leerEnCurso(user.id))
    try {
      const r = await api.get('/solicitudes/?mias=1')
      setLista(r.results)
      setDeCopia(false)
      guardarDato(clave, r.results).catch(() => {})
    } catch {
      setLista((await leerDato(clave).catch(() => null)) || [])
      setDeCopia(true)
    }
  }, [user.id, clave])

  useEffect(() => {
    cargar()
  }, [cargar, online, version])

  // Al llegar un aviso de cambio de alguna solicitud suya (#66), se vuelve a pedir la lista
  useEffect(() => {
    const f = (e) => e.detail?.tipo?.startsWith('solicitud.') && cargar()
    window.addEventListener('ilux:aviso', f)
    return () => window.removeEventListener('ilux:aviso', f)
  }, [cargar])

  async function abrir(id) {
    if (enCurso && enCurso.id !== id && enCurso.sinGuardar) {
      if (!window.confirm('Tienes otra solicitud con cambios sin guardar. ¿Reemplazarla por esta?')) return
    }
    if (enCurso?.id === id) return nav('/solicitudes/nueva')
    try {
      const s = await api.get(`/solicitudes/${id}/`)
      await guardarEnCurso(user.id, desdeApi(s, maestros.catalogo || []))
      nav('/solicitudes/nueva')
    } catch (e) {
      avisar(e.sinConexion ? 'Para abrir una solicitud guardada necesitas señal.' : e.message, 'error')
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
      {deCopia && <p className="ayuda">Sin señal: esta es la última lista descargada en este celular.</p>}
      {lista === null ? (
        <p className="muted">Cargando…</p>
      ) : lista.length === 0 ? (
        <p className="muted">Todavía no tienes solicitudes guardadas.</p>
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
                  <td>{s.numero_mostrado}</td>
                  <td>{s.proyecto_nombre || '—'}</td>
                  <td>
                    <span className={`pill ${s.estado === 'DEVUELTA' ? 'pill-bad' : 'pill-gray'}`}>
                      {s.estado_nombre}
                    </span>
                  </td>
                  <td>{fmtFecha(s.creada_en)}</td>
                  <td>
                    {EDITABLES.includes(s.estado) && (
                      <button type="button" className="btn btn-sec" onClick={() => abrir(s.id)}>
                        {s.estado === 'DEVUELTA' ? 'Corregir' : 'Continuar'}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
