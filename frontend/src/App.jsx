import { Navigate, Route, Routes } from 'react-router-dom'
import Layout from './componentes/Layout.jsx'
import Login from './paginas/Login.jsx'
import NuevaRemision from './paginas/NuevaRemision.jsx'
import Historial from './paginas/Historial.jsx'
import Detalle from './paginas/Detalle.jsx'
import Herramientas from './paginas/Herramientas.jsx'
import Panel from './paginas/Panel.jsx'
import Gestion from './paginas/Gestion.jsx'
import AbrirQr from './paginas/AbrirQr.jsx'
import Recibir from './paginas/Recibir.jsx'
import Pendientes from './paginas/Pendientes.jsx'
import Verificar from './paginas/Verificar.jsx'
import Componentes from './paginas/Componentes.jsx'
import Inicio from './paginas/Inicio.jsx'
import NuevaSolicitud from './paginas/NuevaSolicitud.jsx'
import MisSolicitudes from './paginas/MisSolicitudes.jsx'
import DetalleSolicitud from './paginas/DetalleSolicitud.jsx'
import BandejaAlmacen from './paginas/BandejaAlmacen.jsx'
import PanelSolicitudes from './paginas/PanelSolicitudes.jsx'
import PrepararDespacho from './paginas/PrepararDespacho.jsx'
import CambiarClave from './paginas/CambiarClave.jsx'
import RequiereConexion from './componentes/RequiereConexion.jsx'
import SesionVencida from './paginas/SesionVencida.jsx'
import { useApp } from './contexto.jsx'

export default function App() {
  const { user, puede, sesionVencidaSinSenal } = useApp()
  const gestiona = ['catalogo.gestionar', 'proyectos.gestionar', 'usuarios.gestionar', 'configuracion.gestionar'].some(
    puede,
  )
  return (
    <Routes>
      <Route path="/verificar/:id" element={<Verificar />} />
      {!user ? (
        <Route path="*" element={<Login />} />
      ) : sesionVencidaSinSenal ? (
        // Sin señal y con la sesión vencida no se trabaja; la cola se conserva para cuando vuelva a entrar (#25)
        <Route path="*" element={<SesionVencida />} />
      ) : user.debe_cambiar_clave ? (
        // Con clave temporal no hay otra pantalla hasta cambiarla (#20)
        <Route path="*" element={<CambiarClave obligatorio />} />
      ) : (
        <Route element={<Layout />}>
          {/* Cada perfil solo tiene las rutas que puede usar (#19); el resto lleva a su inicio */}
          <Route path="/" element={puede('remision.preparar') ? <NuevaRemision /> : <Inicio />} />
          {/* Sin RequiereConexion: se llena sin señal con la copia local (D11) */}
          {puede('solicitud.crear') && (
            <>
              <Route path="/solicitudes" element={<MisSolicitudes />} />
              <Route path="/solicitudes/nueva" element={<NuevaSolicitud />} />
            </>
          )}
          {puede('solicitud.ver_todas') && (
            <Route
              path="/panel-solicitudes"
              element={
                <RequiereConexion>
                  <PanelSolicitudes />
                </RequiereConexion>
              }
            />
          )}
          {puede('solicitud.ver_autorizadas') && (
            <Route
              path="/bandeja"
              element={
                <RequiereConexion>
                  <BandejaAlmacen />
                </RequiereConexion>
              }
            />
          )}
          {puede('remision.ver_todas') && (
            <Route
              path="/despachos/:id"
              element={
                <RequiereConexion>
                  <PrepararDespacho />
                </RequiereConexion>
              }
            />
          )}
          {/* Detalle: el operativo lo ve sin señal con la copia del celular; la API decide qué puede ver cada uno */}
          {['solicitud.crear', 'solicitud.ver_todas', 'solicitud.ver_autorizadas'].some(puede) && (
            <Route path="/solicitudes/:id" element={<DetalleSolicitud />} />
          )}
          {puede('remision.ver_todas') && (
            <>
              <Route path="/remisiones" element={<Historial />} />
              <Route path="/remisiones/:id" element={<Detalle />} />
              <Route path="/herramientas" element={<Herramientas />} />
            </>
          )}
          {puede('reportes.ver') && (
            <Route
              path="/panel"
              element={
                <RequiereConexion>
                  <Panel />
                </RequiereConexion>
              }
            />
          )}
          {gestiona && (
            <Route
              path="/gestion"
              element={
                <RequiereConexion>
                  <Gestion />
                </RequiereConexion>
              }
            />
          )}
          <Route path="/r/:token" element={<AbrirQr />} />
          {puede('remision.recibir') && <Route path="/recibir" element={<Recibir />} />}
          <Route path="/pendientes" element={<Pendientes />} />
          <Route
            path="/mi-clave"
            element={
              <RequiereConexion>
                <CambiarClave />
              </RequiereConexion>
            }
          />
          {/* Vitrina de los campos (#24): solo en desarrollo; en el build de producción no existe la ruta */}
          {import.meta.env.DEV && <Route path="/componentes" element={<Componentes />} />}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      )}
    </Routes>
  )
}
