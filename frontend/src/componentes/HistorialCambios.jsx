import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { useApp } from '../contexto.jsx'
import { fmtFecha } from '../util.js'
import { ACCIONES_CON_FOTO, lineasDeCambios } from './historialDatos.js'

// Historial de un documento leído de la bitácora (#34 solicitud, #165 remisión): quién hizo qué y cuándo, con el
// valor anterior y el nuevo. Solo lo monta quien ve la bitácora (líder, director, administrador); la API lo vuelve
// a revisar. Requiere conexión (fuera de D11).
export default function HistorialCambios({ ruta, version }) {
  const { online } = useApp()
  const [filas, setFilas] = useState(null)
  useEffect(() => {
    if (!online) return
    let vivo = true
    api
      .get(ruta)
      .then((r) => vivo && setFilas(Array.isArray(r) ? r : null))
      .catch(() => vivo && setFilas(null))
    return () => {
      vivo = false
    }
  }, [ruta, version, online])
  if (online && !filas?.length) return null
  return (
    <section className="card stack-sm" aria-labelledby="det-bitacora">
      <h2 id="det-bitacora">Cambios registrados</h2>
      {!online ? (
        <p className="ayuda">Sin conexión: el historial necesita señal.</p>
      ) : (
        <ul className="historial">
          {filas.map((r, i) => (
            <Registro key={i} r={r} />
          ))}
        </ul>
      )}
    </section>
  )
}

function Registro({ r }) {
  return (
    <li>
      {fmtFecha(r.fecha)} · {r.usuario_nombre} · {r.accion_nombre}
      {r.detalle ? `: ${r.detalle}` : ''}
      <ListaCambios accion={r.accion} cambios={r.cambios} />
    </li>
  )
}

// Lo que cambió en un registro. Crear y eliminar (la foto completa) van plegados; la bitácora (#166) los pliega todos.
export function ListaCambios({ accion, cambios, plegada = ACCIONES_CON_FOTO.has(accion) }) {
  const lineas = lineasDeCambios(accion, cambios)
  if (!lineas.length) return null
  const lista = (
    <ul className="cambios">
      {lineas.map((l) => (
        <li key={l.campo}>
          <strong>{l.nombre}:</strong> {l.par ? `${l.antes} → ${l.despues}` : l.texto}
          {l.tecnico && <span className="muted"> ({l.tecnico})</span>}
        </li>
      ))}
    </ul>
  )
  if (!plegada) return lista
  return (
    <details>
      <summary>Ver lo que quedó registrado</summary>
      {lista}
    </details>
  )
}
