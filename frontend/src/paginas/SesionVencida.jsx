import { useApp } from '../contexto.jsx'
import Icono from '../componentes/Icono.jsx'

// Sin señal y con la sesión vencida (#25, D11). No se borra nada: lo pendiente se envía al volver a entrar.
export default function SesionVencida() {
  const { pendientes } = useApp()
  return (
    <main className="acceso">
      <div className="acceso-tarjeta stack" role="alert">
        <Icono n="alerta" size={28} />
        <h1>Tu sesión venció</h1>
        <p>
          Para seguir trabajando necesitas señal para volver a entrar.
          {pendientes > 0 && ` Tus ${pendientes} acción(es) pendiente(s) siguen guardadas en este celular.`}
        </p>
      </div>
    </main>
  )
}
