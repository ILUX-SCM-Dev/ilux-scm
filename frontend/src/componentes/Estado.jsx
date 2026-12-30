import Icono from './Icono.jsx'
import { grupoDe, iconoDe } from './estados.js'

const PROTOTIPO = { BORRADOR: 'Borrador', FIRMADA: 'Firmada', ANULADA: 'Anulada' }

// El estado nunca se comunica solo con color: ícono + texto. `nombre` es el que manda la API.
export default function Estado({ estado, nombre }) {
  return (
    <span className={'estado estado-' + grupoDe(estado)}>
      <Icono n={iconoDe(estado)} size={14} trazo={2.4} />
      {nombre || PROTOTIPO[estado] || estado}
    </span>
  )
}
