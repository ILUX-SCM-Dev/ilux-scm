import { useApp } from '../contexto.jsx'
import Marca from './Marca.jsx'

// La cara de la app antes de entrar: logo, tarjeta centrada y fondo. Ingreso y contraseña nueva (AUD-117)
export default function PantallaAcceso({ titulo, children, onSubmit }) {
  const { empresa } = useApp()
  return (
    <div className="acceso">
      <main className="acceso-panel">
        <form className="acceso-caja" onSubmit={onSubmit} noValidate>
          <Marca empresa={empresa} className="acceso-logo-movil" />
          {titulo}
          {children}
        </form>
      </main>
    </div>
  )
}
