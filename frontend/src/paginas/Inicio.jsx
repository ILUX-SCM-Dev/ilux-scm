import { Link } from 'react-router-dom'
import { useApp } from '../contexto.jsx'
import EsperaPorTi from '../componentes/EsperaPorTi.jsx'
import Icono from '../componentes/Icono.jsx'
import { menuDe } from '../componentes/menu.js'

// Inicio (#19): lo que espera por la persona y, debajo, todo lo que su perfil puede abrir (la misma lista del menú).
export default function Inicio() {
  const { user, puede, empresa } = useApp()
  const falta = puede('configuracion.gestionar') ? empresa?.falta_identidad || [] : []
  const accesos = menuDe(puede)
  return (
    <div className="stack">
      <div className="cab-pagina">
        <h1>Hola, {user.nombre}</h1>
        <p className="muted">Perfil: {user.perfil_nombre || 'sin perfil'}.</p>
      </div>
      {falta.length > 0 && (
        <div className="banner banner-info" role="note">
          <Icono n="info" size={20} />
          <span>
            Falta {falta.map((x) => (x === 'logo' ? 'el logo' : 'el nombre')).join(' y ')} de la empresa. Salen en la
            app y en todos los documentos. <Link to="/gestion?ver=empresa">Ponerlos en Gestión</Link>
          </span>
        </div>
      )}
      <EsperaPorTi />
      {accesos.length ? (
        <nav className="accesos" aria-label="Accesos">
          {accesos.map((m) => (
            <Link key={m.ruta} to={m.ruta} className="acceso-dir">
              <Icono n={m.icono} size={24} />
              <span>
                <strong>{m.texto}</strong>
                <small>{m.ayuda}</small>
              </span>
            </Link>
          ))}
        </nav>
      ) : (
        <p className="card">
          {user.perfil
            ? 'Tu perfil no tiene pantallas asignadas. Pide ayuda al administrador.'
            : 'Tu usuario todavía no tiene perfil. Pide a la líder de servicios o al administrador que te asigne uno.'}
        </p>
      )}
    </div>
  )
}
