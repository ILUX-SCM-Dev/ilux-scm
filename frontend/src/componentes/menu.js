// Lo que cada perfil puede abrir, en un solo sitio: lo usan el menú y la pantalla de Inicio.
// `incluye`: las direcciones que pertenecen a esa sección. El detalle de una solicitud o de una remisión también resalta
// la sección de la que sale (AUD-97); si dos secciones coinciden, gana la primera que la persona puede ver.
// `ayuda`: qué se hace ahí, para los accesos de Inicio
const MENU = [
  {
    accion: 'tablero.ver',
    ruta: '/tablero',
    texto: 'Tablero',
    ayuda: 'Cómo van las solicitudes y las remisiones',
    icono: 'grafica',
    incluye: ['tablero'],
  },
  {
    accion: 'solicitud.crear',
    ruta: '/solicitudes',
    texto: 'Mis solicitudes',
    ayuda: 'Pide material y mira cómo va cada solicitud',
    corto: 'Solicitudes',
    icono: 'lista',
    incluye: ['solicitudes', 'despachos'],
  },
  {
    accion: 'remision.recibir',
    ruta: '/recibir',
    texto: 'Recibir',
    ayuda: 'Escanea el código de la remisión y firma lo que llegó',
    icono: 'scan',
    incluye: ['recibir', 'r'],
  },
  {
    accion: 'solicitud.ver_todas',
    ruta: '/panel-solicitudes',
    texto: 'Solicitudes',
    ayuda: 'Revisa las que llegan y consulta las demás',
    icono: 'lista',
    incluye: ['panel-solicitudes', 'solicitudes'],
  },
  {
    accion: 'solicitud.ver_autorizadas',
    ruta: '/bandeja',
    texto: 'Bandeja',
    ayuda: 'Las autorizadas que faltan por despachar',
    icono: 'caja',
    incluye: ['bandeja', 'solicitudes'],
  },
  {
    accion: 'remision.ver_todas',
    ruta: '/remisiones',
    texto: 'Historial',
    ayuda: 'Remisiones generadas, con sus documentos',
    icono: 'lista',
    incluye: ['remisiones', 'despachos'],
  },
  {
    accion: 'reportes.ver',
    ruta: '/reportes',
    texto: 'Reportes',
    ayuda: 'Descarga el Excel con lo pedido y lo enviado',
    icono: 'excel',
    incluye: ['reportes'],
  },
  {
    accion: 'bitacora.ver',
    ruta: '/bitacora',
    texto: 'Bitácora',
    ayuda: 'Quién hizo cada cambio y cuándo',
    icono: 'reloj',
    incluye: ['bitacora'],
  },
  {
    accion: ['catalogo.gestionar', 'proyectos.gestionar', 'usuarios.gestionar', 'configuracion.gestionar'],
    ruta: '/gestion',
    texto: 'Gestión',
    ayuda: 'Catálogo, proyectos, clientes y usuarios',
    icono: 'ajustes',
    incluye: ['gestion'],
  },
]

export const menuDe = (puede) => MENU.filter((m) => [].concat(m.accion).some((a) => puede(a)))

export function seccionActiva(menu, direccion) {
  const primera = direccion.split('/')[1]
  return menu.find((m) => m.incluye.includes(primera))?.ruta
}
