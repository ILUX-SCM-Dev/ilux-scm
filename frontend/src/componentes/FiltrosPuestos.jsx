import Icono from './Icono.jsx'

// Los filtros con que se abrió la lista desde el tablero, cada uno con su botón para quitarlo
export default function FiltrosPuestos({ lista, onQuitar }) {
  if (!lista.length) return null
  return (
    <ul className="filtros-puestos" aria-label="Filtros puestos">
      {lista.map((x) => (
        <li key={x.texto}>
          {x.texto}
          <button type="button" aria-label={`Quitar el filtro: ${x.texto}`} onClick={() => onQuitar(x.quitar)}>
            <Icono n="x" size={18} />
          </button>
        </li>
      ))}
    </ul>
  )
}
