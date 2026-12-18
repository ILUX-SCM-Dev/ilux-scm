import { Link, NavLink, Outlet } from 'react-router-dom'
import { useApp } from '../contexto.jsx'
import Campana from './Campana.jsx'
import Icono from './Icono.jsx'
import Marca from './Marca.jsx'

export default function Layout() {
  const { user, salir, online, cola, pendientes, puede, toast, empresa, enVivo } = useApp()
  // AUD-44: las detenidas por depender de una rechazada no las rechazó el servidor; se cuentan aparte
  const rechazadas = cola.filter((c) => c.estado === 'rechazada').length
  const detenidas = cola.length - pendientes - rechazadas
  const gestiona = ['catalogo.gestionar', 'proyectos.gestionar', 'usuarios.gestionar', 'configuracion.gestionar'].some(
    puede,
  )
  const hayMenu =
    gestiona ||
    ['solicitud.crear', 'solicitud.ver_todas', 'remision.preparar', 'remision.ver_todas', 'reportes.ver'].some(puede)
  return (
    <div className="app">
      <a className="saltar" href="#contenido">
        Saltar al contenido
      </a>
      <header className="cabecera">
        <div className="cabecera-fila">
          <Link to="/" className="marca" aria-label={`${empresa?.nombre || 'SCM'} – Inicio`}>
            <Marca empresa={empresa} />
          </Link>
          <div className="usuario">
            <span
              className={'estado-red' + (online ? '' : ' sin')}
              title={online && !enVivo ? 'Sin avisos en vivo: los cambios de otros se ven al recargar' : undefined}
            >
              {online ? (enVivo ? 'En línea · en vivo' : 'En línea') : 'Sin conexión'}
            </span>
            <span className="usuario-nombre">{user.nombre}</span>
            <span className={'pill perfil-usuario ' + (user.perfil === 'ADMIN' ? 'pill-amber' : 'pill-gray')}>
              {user.perfil_nombre || 'Sin perfil'}
            </span>
            <Campana />
            <Link to="/mi-clave" className="btn-salir" aria-label="Cambiar mi contraseña" title="Cambiar mi contraseña">
              <Icono n="llave" size={18} />
            </Link>
            <button className="btn-salir" onClick={salir} aria-label="Salir">
              <Icono n="salir" size={18} /> <span className="solo-escritorio">Salir</span>
            </button>
          </div>
        </div>
      </header>
      {hayMenu && (
        <nav className="nav" aria-label="Principal">
          <div className="nav-interno">
            {puede('solicitud.crear') && (
              <NavLink to="/solicitudes">
                <Icono n="lista" />
                <span>
                  <span className="solo-escritorio">Mis </span>solicitudes
                </span>
              </NavLink>
            )}
            {puede('remision.recibir') && (
              <NavLink to="/recibir">
                <Icono n="scan" />
                <span>Recibir</span>
              </NavLink>
            )}
            {puede('solicitud.ver_todas') && (
              <NavLink to="/panel-solicitudes">
                <Icono n="lista" />
                <span>Solicitudes</span>
              </NavLink>
            )}
            {puede('solicitud.ver_autorizadas') && (
              <NavLink to="/bandeja">
                <Icono n="caja" />
                <span>Bandeja</span>
              </NavLink>
            )}
            {puede('remision.preparar') && (
              <NavLink to="/" end>
                <Icono n="scan" />
                <span>
                  Nueva<span className="solo-escritorio"> remisión</span>
                </span>
              </NavLink>
            )}
            {puede('remision.ver_todas') && (
              <>
                <NavLink to="/remisiones">
                  <Icono n="lista" />
                  <span>Historial</span>
                </NavLink>
                <NavLink to="/herramientas">
                  <Icono n="llave" />
                  <span>Herramientas</span>
                </NavLink>
              </>
            )}
            {puede('reportes.ver') && (
              <NavLink to="/panel">
                <Icono n="grafica" />
                <span>Panel</span>
              </NavLink>
            )}
            {gestiona && (
              <NavLink to="/gestion">
                <Icono n="ajustes" />
                <span>Gestión</span>
              </NavLink>
            )}
          </div>
        </nav>
      )}
      {!online && (
        <div className="banner-caja">
          <div className="banner banner-warn" role="status">
            <Icono n="sinred" size={20} />
            <span>Sin conexión. Puedes seguir trabajando: lo que hagas se envía al volver la señal.</span>
          </div>
        </div>
      )}
      {cola.length > 0 && (
        <div className="banner-caja">
          <div className="banner banner-info">
            <Icono n="info" size={20} />
            <span>
              {pendientes > 0 && `${pendientes} pendiente(s) de enviar. `}
              {rechazadas > 0 && `${rechazadas} rechazada(s) por el servidor. `}
              {detenidas > 0 && `${detenidas} detenida(s) por depender de una rechazada. `}
              <Link to="/pendientes">Ver</Link>
            </span>
          </div>
        </div>
      )}
      <main className="main" id="contenido" tabIndex={-1}>
        <Outlet />
      </main>
      {toast && (
        <div className={'toast toast-' + toast.tipo} role={toast.tipo === 'error' ? 'alert' : 'status'} key={toast.id}>
          <Icono n={toast.tipo === 'error' ? 'alerta' : 'check'} size={20} />
          <span>{toast.texto}</span>
        </div>
      )}
    </div>
  )
}
