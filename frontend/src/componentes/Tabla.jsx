import { Children, cloneElement, isValidElement } from 'react'

// Todas las listas de la app (AUD-104). En pantallas anchas es una tabla; por debajo de 720 px cada fila se ve como una
// tarjeta con el nombre de cada dato. Es la misma tabla: solo cambian los estilos (.tabla en styles.css).
//
// `columnas`: [encabezado, lugar en la tarjeta]. Los hijos son las filas: <tr> con un <td> por columna.
//   numero    arriba a la izquierda, sin nombre (el número de la solicitud o de la remisión)
//   estado    arriba a la derecha, sin nombre
//   nombre    renglón completo, sin nombre (un elemento, un proyecto, una persona)
//   corto     comparte renglón con los demás cortos
//   cantidad  como corto, en negrilla y alineada a la derecha en la tabla
//   unidad    como corto, sin nombre: va después de la cantidad (con dos o más cantidades se usa corto)
//   acciones  renglón completo al final, sin nombre
//   oculto    no sale en la tarjeta (el número de la fila)
//   sin lugar: renglón completo con su nombre
const NUMERICOS = ['cantidad']

export default function Tabla({ etiqueta, columnas, className = '', ocupada, tarjeta, children }) {
  // display: block en una tabla le quita su significado a los lectores de pantalla: los role explícitos lo conservan
  const fila = (tr) => {
    if (!isValidElement(tr)) return tr
    const celdas = Children.toArray(tr.props.children)
    return cloneElement(
      tr,
      { role: 'row' },
      celdas.map((td, i) => {
        const [titulo, lugar] = celdas.length === columnas.length ? columnas[i] : ['', 'nombre']
        return cloneElement(td, {
          key: i,
          role: 'cell',
          'data-titulo': titulo,
          'data-lugar': lugar,
          className: [td.props.className, NUMERICOS.includes(lugar) && 'num'].filter(Boolean).join(' ') || undefined,
        })
      }),
    )
  }
  return (
    <div
      className={'tabla-scroll' + (tarjeta ? ' card' : '')}
      role="region"
      aria-label={etiqueta}
      tabIndex={0}
      aria-busy={ocupada}
    >
      <table className={`tabla ${className}`.trim()} role="table">
        <thead role="rowgroup">
          <tr role="row">
            {columnas.map(([titulo, lugar], i) => (
              <th key={i} role="columnheader" className={NUMERICOS.includes(lugar) ? 'num' : undefined}>
                {titulo}
              </th>
            ))}
          </tr>
        </thead>
        <tbody role="rowgroup">{Children.map(children, fila)}</tbody>
      </table>
    </div>
  )
}
