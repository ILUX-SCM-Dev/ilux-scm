// A qué grupo pertenece cada estado (AUD-100). El color y el ícono salen del grupo; el nombre, siempre escrito.
//   espera: alguien tiene que decidir · marcha: almacén o el camino · listo: terminó bien · problema: hay que mirarlo
const GRUPOS = {
  borrador: ['EN_ELABORACION', 'BORRADOR'],
  espera: ['EN_REVISION', 'PENDIENTE_APROBACION_CLIENTE', 'PENDIENTE_AUTORIZACION'],
  marcha: ['AUTORIZADA', 'EN_PROCESO_DESPACHO', 'EN_PREPARACION', 'GENERADA', 'DESPACHADA'],
  listo: ['REMISIONADA', 'RECIBIDA', 'FIRMADA'],
  problema: ['DEVUELTA', 'PENDIENTE_ENTREGA', 'RECIBIDA_NOVEDADES'],
  anulado: ['CANCELADA', 'ANULADA'],
}
const ICONOS = { borrador: 'lapiz', espera: 'reloj', marcha: 'caja', listo: 'check', problema: 'alerta', anulado: 'x' }

const DE_ESTADO = Object.fromEntries(Object.entries(GRUPOS).flatMap(([g, l]) => l.map((e) => [e, g])))
export const grupoDe = (estado) => DE_ESTADO[estado] || 'borrador'
export const iconoDe = (estado) => ICONOS[grupoDe(estado)]
