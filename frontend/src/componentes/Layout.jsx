import { Link, Outlet, useLocation } from 'react-router-dom'
import { useApp } from '../contexto.jsx'
import Campana from './Campana.jsx'
import Icono from './Icono.jsx'
import Marca from './Marca.jsx'
import { menuDe, seccionActiva } from './menu.js'
import { plural } from '../formato.js'

export default function Layout() {
  const { user, salir, online, cola, pendientes, puede, toast, empresa, enVivo } = useApp()
  // AUD-44: las detenidas por depender de una rechazada no las rechazó el servidor; se cuentan aparte
  const rechazadas = cola.filter((c) => c.estado === 'rechazada').length
  const detenidas = cola.length - pendientes - rechazadas
  const menu = menuDe(puede)
  const activa = seccionActiva(menu, useLocation().pathname)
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
            {/* AUD-117: con texto también en el celular, donde no cabe además el dibujo */}
            <Link to="/mi-clave" className="btn-salir con-texto" aria-label="Cambiar mi clave o contraseña">
              <Icono n="llave" size={18} /> <span className="solo-celular">Clave</span>
              <span className="solo-escritorio">Contraseña</span>
            </Link>
            <button className="btn-salir con-texto" onClick={salir}>
              <Icono n="salir" size={18} /> Salir
            </button>
          </div>
        </div>
      </header>
      {menu.length > 0 && (
        <nav className="nav" aria-label="Principal">
          <div className="nav-interno">
            {menu.map((m) => (
              <Link key={m.ruta} to={m.ruta} aria-current={m.ruta === activa ? 'page' : undefined}>
                <Icono n={m.icono} />
                {m.corto && <span className="solo-celular">{m.corto}</span>}
                <span className={m.corto && 'solo-escritorio'}>{m.texto}</span>
              </Link>
            ))}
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
              {pendientes > 0 && `${plural(pendientes, 'pendiente', 'pendientes')} de enviar. `}
              {rechazadas > 0 && `${plural(rechazadas, 'acción no se pudo', 'acciones no se pudieron')} guardar. `}
              {detenidas > 0 && `${plural(detenidas, 'detenida', 'detenidas')} hasta que la arregles. `}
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
