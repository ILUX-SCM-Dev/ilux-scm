import { useApp } from '../contexto.jsx'
import Icono from './Icono.jsx'

// Pantallas fuera del alcance sin conexión (D11, #25): administración, paneles, autorizaciones, despacho…
export default function RequiereConexion({ children }) {
  const { online } = useApp()
  if (online) return children
  return (
    <div className="vacio" role="status">
      <Icono n="sinred" size={28} />
      <strong>Esta pantalla requiere conexión</strong>
      <span>Sin señal puedes consultar lo guardado y seguir con tu trabajo en obra. Lo demás vuelve con la señal.</span>
    </div>
  )
}
