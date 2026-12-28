import { Link } from 'react-router-dom'
import { useApp } from '../contexto.jsx'
import Icono from '../componentes/Icono.jsx'

// Inicio para los perfiles que no crean remisiones (#19). Muestra a dónde puede ir cada uno.
// Las pantallas de solicitudes (operativo, líder, Diana) y de recepción llegan en las Fases 2 y 4.
export default function Inicio() {
  const { user, puede, empresa } = useApp()
  const falta = puede('configuracion.gestionar') ? empresa?.falta_identidad || [] : []
  const accesos = [
    ['solicitud.crear', '/solicitudes', 'Mis solicitudes'],
    ['remision.recibir', '/recibir', 'Recibir una remisión'],
    ['solicitud.ver_todas', '/panel-solicitudes', 'Solicitudes'],
    ['remision.ver_todas', '/remisiones', 'Historial de remisiones'],
    ['catalogo.gestionar', '/gestion', 'Gestión de catálogo y proyectos'],
  ].filter(([accion]) => puede(accion))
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
      <section className="card stack">
        {accesos.length ? (
          <ul className="lista-accesos">
            {accesos.map(([, ruta, texto]) => (
              <li key={ruta}>
                <Link to={ruta}>{texto}</Link>
              </li>
            ))}
          </ul>
        ) : (
          <p>
            {user.perfil
              ? 'Las pantallas de tu perfil (solicitudes y recepción) llegan en las próximas versiones.'
              : 'Tu usuario todavía no tiene perfil. Pide a la líder de servicios o al administrador que te asigne uno.'}
          </p>
        )}
      </section>
    </div>
  )
}
