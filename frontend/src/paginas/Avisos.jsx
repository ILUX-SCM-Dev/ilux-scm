import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api.js'
import { destinoAviso } from '../componentes/destinoAviso.js'
import Icono from '../componentes/Icono.jsx'
import { useConsultaVigente } from '../consultaVigente.js'
import { useApp } from '../contexto.jsx'
import { fmtFecha } from '../util.js'
import { useAviso } from '../vivo/useAviso.js'

// Centro de avisos (#55, §13, D22): todos mis avisos guardados, sin leer o todos, de a 50. La campana muestra los
// últimos; aquí está el resto. Requiere conexión (la ruta va dentro de RequiereConexion): la API es la fuente de
// verdad. Llega un aviso en vivo o vuelve la señal y la lista se vuelve a pedir.
const PESTANAS = [
  ['no_leidas', 'Sin leer'],
  ['', 'Todos'],
]

export default function Avisos() {
  const { marcarLeidas, puede } = useApp()
  const nav = useNavigate()
  const [estado, setEstado] = useState('no_leidas')
  const [datos, setDatos] = useState({ results: [], count: 0, next: null, no_leidas: 0 })
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')
  const consulta = useConsultaVigente()

  const cargar = useCallback(async () => {
    const turno = consulta.nueva()
    setCargando(true)
    setError('')
    try {
      const r = await api.get('/notificaciones/bandeja/' + (estado ? `?estado=${estado}` : ''))
      if (consulta.vigente(turno)) setDatos(r)
    } catch (e) {
      if (consulta.vigente(turno)) setError(e.message)
    } finally {
      if (consulta.vigente(turno)) setCargando(false)
    }
  }, [estado, consulta])

  useEffect(() => {
    cargar()
  }, [cargar])
  // Cualquier aviso dirigido (no los de refresco) puede ser uno nuevo de esta persona
  useAviso(['solicitud.', 'remision.'], (m) => m.tipo.endsWith('.cambio') || cargar())

  async function mas() {
    if (!datos.next) return
    const turno = consulta.nueva()
    try {
      const r = await api.get('/notificaciones/bandeja/' + new URL(datos.next).search)
      if (!consulta.vigente(turno)) return
      setDatos((d) => {
        const ya = new Set(d.results.map((x) => x.id))
        return { ...r, results: [...d.results, ...r.results.filter((x) => !ya.has(x.id))] }
      })
    } catch (e) {
      if (consulta.vigente(turno)) setError(e.message)
    }
  }

  async function todas() {
    await marcarLeidas() // también baja el contador de la campana
    cargar()
  }

  function abrir(x) {
    if (!x.leida_en) {
      marcarLeidas([x.id])
      const ahora = new Date().toISOString()
      setDatos((d) => ({
        ...d,
        no_leidas: Math.max(0, d.no_leidas - 1),
        results: d.results.map((y) => (y.id === x.id ? { ...y, leida_en: ahora } : y)),
      }))
    }
    const destino = destinoAviso(x, puede)
    if (destino) nav(destino)
  }

  return (
    <div className="stack">
      <div className="cab-pagina">
        <h1>Avisos</h1>
        <p className="muted">
          Lo que el sistema te avisó, también lo que llegó mientras no tenías señal. Los leídos se guardan 90 días.
        </p>
      </div>
      <div className="fila-entre">
        <div className="tabs" role="tablist" aria-label="Qué avisos ver">
          {PESTANAS.map(([k, t]) => (
            <button
              key={k || 'todos'}
              type="button"
              role="tab"
              aria-selected={estado === k}
              className={estado === k ? 'activa' : ''}
              onClick={() => setEstado(k)}
            >
              {t}
            </button>
          ))}
        </div>
        {datos.no_leidas > 0 && (
          <button type="button" className="btn btn-sec" onClick={todas}>
            Marcar todos como leídos ({datos.no_leidas})
          </button>
        )}
      </div>
      {error && (
        <p className="msg-error" role="alert">
          <Icono n="alerta" size={18} />
          {error}
        </p>
      )}
      {!cargando && datos.results.length === 0 && !error && (
        <div className="vacio">
          <Icono n="campana" size={28} />
          <strong>{estado === 'no_leidas' ? 'No tienes avisos sin leer' : 'No tienes avisos'}</strong>
          <span>Aquí aparecen las solicitudes, autorizaciones, remisiones y recepciones que te tocan.</span>
        </div>
      )}
      {datos.results.length > 0 && (
        <ul className="campana-lista avisos-lista" aria-busy={cargando}>
          {datos.results.map((x) => (
            <li key={x.id}>
              <button type="button" className={x.leida_en ? 'leida' : 'nueva'} onClick={() => abrir(x)}>
                <span>
                  {x.texto}
                  {x.numero ? ` · ${x.numero}` : ''}
                </span>
                <small>{fmtFecha(x.creada)}</small>
              </button>
            </li>
          ))}
        </ul>
      )}
      {datos.next && (
        <button type="button" className="btn btn-sec" onClick={mas}>
          Cargar más ({datos.count - datos.results.length} restantes)
        </button>
      )}
    </div>
  )
}
