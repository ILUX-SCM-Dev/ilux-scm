import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api.js'
import { destinoAviso } from '../componentes/destinoAviso.js'
import Icono from '../componentes/Icono.jsx'
import { useConsultaVigente } from '../consultaVigente.js'
import { useApp } from '../contexto.jsx'
import { fmtFecha } from '../util.js'
import { paginaSiguiente, useALaVista } from '../vivo/paginas.js'
import { useAviso } from '../vivo/useAviso.js'
import Pestanas from '../componentes/Pestanas.jsx'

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
  const vista = useALaVista(datos.results)

  const cargar = useCallback(
    async (enVivo = false) => {
      const turno = consulta.nueva()
      setCargando(true)
      setError('')
      try {
        const ruta = '/notificaciones/bandeja/' + (estado ? `?estado=${estado}` : '')
        const r = await (enVivo ? vista.refrescar(ruta) : api.get(ruta)) // AUD-139: sin encoger la lista
        if (consulta.vigente(turno)) setDatos(r)
      } catch (e) {
        if (consulta.vigente(turno)) setError(e.message)
      } finally {
        if (consulta.vigente(turno)) setCargando(false)
      }
    },
    [estado, consulta, vista],
  )

  useEffect(() => {
    cargar()
  }, [cargar])
  // Cualquier aviso dirigido (no los de refresco) puede ser uno nuevo de esta persona
  useAviso(['solicitud.', 'remision.'], (m) => m.tipo.endsWith('.cambio') || cargar(true))

  async function mas() {
    if (!datos.next) return
    const turno = consulta.actual()
    vista.pideMas()
    try {
      const r = await paginaSiguiente(datos.next)
      if (consulta.vigente(turno)) setDatos((d) => vista.sumar(d, r))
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
        <Pestanas lista={PESTANAS} activa={estado} onCambio={setEstado} etiqueta="Qué avisos ver" />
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
                  {x.numero && (
                    <>
                      {' · '}
                      <span className="sin-corte">{x.numero}</span>
                    </>
                  )}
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
