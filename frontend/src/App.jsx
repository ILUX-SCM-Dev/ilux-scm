import { Navigate, Route, Routes } from 'react-router-dom'
import Layout from './componentes/Layout.jsx'
import Login from './paginas/Login.jsx'
import NuevaRemision from './paginas/NuevaRemision.jsx'
import Historial from './paginas/Historial.jsx'
import Detalle from './paginas/Detalle.jsx'
import Herramientas from './paginas/Herramientas.jsx'
import Panel from './paginas/Panel.jsx'
import Gestion from './paginas/Gestion.jsx'
import Pendientes from './paginas/Pendientes.jsx'
import Verificar from './paginas/Verificar.jsx'
import Componentes from './paginas/Componentes.jsx'
import Inicio from './paginas/Inicio.jsx'
import CambiarClave from './paginas/CambiarClave.jsx'
import { useApp } from './contexto.jsx'

export default function App() {
  const { user, puede } = useApp()
  const gestiona = ['catalogo.gestionar', 'proyectos.gestionar', 'usuarios.gestionar', 'configuracion.gestionar'].some(
    puede,
  )
  return (
    <Routes>
      <Route path="/verificar/:id" element={<Verificar />} />
      {!user ? (
        <Route path="*" element={<Login />} />
      ) : user.debe_cambiar_clave ? (
        // Con clave temporal no hay otra pantalla hasta cambiarla (#20)
        <Route path="*" element={<CambiarClave obligatorio />} />
      ) : (
        <Route element={<Layout />}>
          {/* Cada perfil solo tiene las rutas que puede usar (#19); el resto lleva a su inicio */}
          <Route path="/" element={puede('remision.preparar') ? <NuevaRemision /> : <Inicio />} />
          {puede('remision.ver_todas') && (
            <>
              <Route path="/remisiones" element={<Historial />} />
              <Route path="/remisiones/:id" element={<Detalle />} />
              <Route path="/herramientas" element={<Herramientas />} />
            </>
          )}
          {puede('reportes.ver') && <Route path="/panel" element={<Panel />} />}
          {gestiona && <Route path="/gestion" element={<Gestion />} />}
          <Route path="/pendientes" element={<Pendientes />} />
          <Route path="/mi-clave" element={<CambiarClave />} />
          {/* Vitrina de los campos (#24): solo en desarrollo; en el build de producción no existe la ruta */}
          {import.meta.env.DEV && <Route path="/componentes" element={<Componentes />} />}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      )}
    </Routes>
  )
}
