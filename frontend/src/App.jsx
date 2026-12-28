import { Navigate, Route, Routes } from 'react-router-dom'
import Layout from './componentes/Layout.jsx'
import Login from './paginas/Login.jsx'
import Historial from './paginas/Historial.jsx'
import Gestion from './paginas/Gestion.jsx'
import AbrirQr from './paginas/AbrirQr.jsx'
import Recibir from './paginas/Recibir.jsx'
import Pendientes from './paginas/Pendientes.jsx'
import Componentes from './paginas/Componentes.jsx'
import Inicio from './paginas/Inicio.jsx'
import NuevaSolicitud from './paginas/NuevaSolicitud.jsx'
import MisSolicitudes from './paginas/MisSolicitudes.jsx'
import DetalleSolicitud from './paginas/DetalleSolicitud.jsx'
import BandejaAlmacen from './paginas/BandejaAlmacen.jsx'
import PanelSolicitudes from './paginas/PanelSolicitudes.jsx'
import PrepararDespacho from './paginas/PrepararDespacho.jsx'
import Reportes from './paginas/Reportes.jsx'
import Tablero from './paginas/Tablero.jsx'
import Bitacora from './paginas/Bitacora.jsx'
import Avisos from './paginas/Avisos.jsx'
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
          {/* #46: la remisión vieja se retiró; almacén empieza en su bandeja */}
          {/* D32: la directora empieza en su tablero */}
          <Route
            path="/"
            element={
              puede('remision.preparar') ? (
                <Navigate to="/bandeja" replace />
              ) : puede('tablero.ver') ? (
                <Navigate to="/tablero" replace />
              ) : (
                <Inicio />
              )
            }
          />
          {puede('tablero.ver') && (
            <Route
              path="/tablero"
              element={
                <RequiereConexion>
                  <Tablero />
                </RequiereConexion>
              }
            />
          )}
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
          {/* AUD-106: el operativo abre las de sus solicitudes, sin acciones; la API decide cuáles son */}
          {['remision.ver_todas', 'remision.ver_propias'].some(puede) && (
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
          {/* #171: el historial pide a la API cada filtro; sin señal la pantalla lo avisa (D11) */}
          {puede('remision.ver_todas') && (
            <Route
              path="/remisiones"
              element={
                <RequiereConexion>
                  <Historial />
                </RequiereConexion>
              }
            />
          )}
          {puede('reportes.ver') && (
            <Route
              path="/reportes"
              element={
                <RequiereConexion>
                  <Reportes />
                </RequiereConexion>
              }
            />
          )}
          {/* #55: el centro de avisos es de toda persona con sesión; requiere conexión (D11). Se entra por la campana */}
          <Route
            path="/avisos"
            element={
              <RequiereConexion>
                <Avisos />
              </RequiereConexion>
            }
          />
          {/* #166: la bitácora con filtros es de líder, director y administrador; requiere conexión (fuera de D11) */}
          {puede('bitacora.ver') && (
            <Route
              path="/bitacora"
              element={
                <RequiereConexion>
                  <Bitacora />
                </RequiereConexion>
              }
            />
          )}
          {/* #46: Herramientas, devoluciones y el panel de indicadores son de la fase 2: su código se conserva
              (paginas/Herramientas.jsx y paginas/Panel.jsx) pero la app no los muestra */}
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
