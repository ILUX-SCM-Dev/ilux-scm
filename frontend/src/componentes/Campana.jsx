import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useApp } from '../contexto.jsx'
import { fmtFecha } from '../util.js'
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
    // El operativo ve sus solicitudes; las bandejas de la líder, el director y almacén llegan con #32–#36
    if (x.tipo.startsWith('solicitud.') && puede('solicitud.crear')) nav('/solicitudes')
  }

  return (
    <div className="campana" ref={caja}>
      <button
        type="button"
        className="btn-salir"
        aria-expanded={abierta}
        aria-label={n ? `Notificaciones: ${n} sin leer` : 'Notificaciones'}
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
        <div className="campana-panel" role="dialog" aria-label="Notificaciones">
          <div className="fila-entre">
            <strong>Notificaciones</strong>
            {n > 0 && (
              <button type="button" className="btn btn-sec" onClick={() => marcarLeidas()}>
                Marcar todas como leídas
              </button>
            )}
          </div>
          {notificaciones.results.length === 0 ? (
            <p className="muted">No tienes notificaciones.</p>
          ) : (
            <ul className="campana-lista">
              {notificaciones.results.map((x) => (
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
        </div>
      )}
    </div>
  )
}
