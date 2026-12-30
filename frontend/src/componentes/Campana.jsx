import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useApp } from '../contexto.jsx'
import { fmtFecha } from '../util.js'
import { destinoAviso } from './destinoAviso.js'
import Icono from './Icono.jsx'

// Notificaciones guardadas (#66): la campana muestra cuántas faltan por leer y las últimas 50.
// Llegan en vivo por el WebSocket y, si el celular estaba sin señal, se piden al volver.
export default function Campana() {
  const { notificaciones, marcarLeidas, puede } = useApp()
  const nav = useNavigate()
  const [abierta, setAbierta] = useState(false)
  const caja = useRef(null)
  const n = notificaciones.no_leidas

  useEffect(() => {
    if (!abierta) return
    const fuera = (e) => caja.current && !caja.current.contains(e.target) && setAbierta(false)
    const esc = (e) => e.key === 'Escape' && setAbierta(false)
    document.addEventListener('pointerdown', fuera)
    document.addEventListener('keydown', esc)
    return () => {
      document.removeEventListener('pointerdown', fuera)
      document.removeEventListener('keydown', esc)
    }
  }, [abierta])

  function abrir(x) {
    if (!x.leida_en) marcarLeidas([x.id])
    setAbierta(false)
    const destino = destinoAviso(x, puede) // #55: la misma regla que la bandeja
    if (destino) nav(destino)
  }

  return (
    <div className="campana" ref={caja}>
      <button
        type="button"
        className="btn-salir"
        aria-expanded={abierta}
        aria-label={n ? `Avisos: ${n} sin leer` : 'Avisos'}
        onClick={() => setAbierta((a) => !a)}
      >
        <Icono n="campana" size={18} />
        {n > 0 && (
          <span className="campana-n" aria-hidden="true">
            {n > 99 ? '99+' : n}
          </span>
        )}
      </button>
      {abierta && (
        <div className="campana-panel" role="dialog" aria-label="Avisos">
          <div className="fila-entre">
            <strong>Avisos</strong>
            {n > 0 && (
              <button type="button" className="btn btn-sec" onClick={() => marcarLeidas()}>
                Marcar todos como leídos
              </button>
            )}
          </div>
          {notificaciones.results.length === 0 ? (
            <p className="muted">No tienes avisos.</p>
          ) : (
            <ul className="campana-lista">
              {notificaciones.results.map((x) => (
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
          {/* #55: la bandeja completa, con leídas y no leídas */}
          <Link to="/avisos" className="campana-todos" onClick={() => setAbierta(false)}>
            Ver todos los avisos
          </Link>
        </div>
      )}
    </div>
  )
}
