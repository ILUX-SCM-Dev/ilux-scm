import { useState } from 'react'
import Campo from './Campo.jsx'
import Combo from './Combo.jsx'

// Lista desplegable con búsqueda que NO admite valores nuevos (D21: proyecto y cliente).
// `valor` es el `valor` de la opción elegida (o null); `onCambio(valor, opcion)`.
// Si la opción elegida no está en `opciones` (por ejemplo un proyecto archivado en una solicitud vieja),
// pasa `etiquetaActual` para mostrar su nombre.
export default function ListaBusqueda({
  etiqueta,
  opciones = [],
  valor,
  onCambio,
  etiquetaActual,
  buscar,
  minLetras = 2,
  placeholder = 'Escribe para buscar…',
  ayuda,
  error,
  requerido,
  deshabilitado,
}) {
  const elegida = opciones.find((o) => o.valor === valor)
  const nombre = valor === null || valor === undefined ? '' : (elegida?.etiqueta ?? etiquetaActual ?? '')
  const [texto, setTexto] = useState(nombre)
  const [anterior, setAnterior] = useState(nombre)
  if (nombre !== anterior) {
    setAnterior(nombre)
    setTexto(nombre)
  }

  return (
    <Campo etiqueta={etiqueta} ayuda={ayuda} error={error} requerido={requerido}>
      {(a11y) => (
        <Combo
          modo="lista"
          a11y={a11y}
          texto={texto}
          setTexto={setTexto}
          opciones={opciones}
          buscar={buscar}
          minLetras={minLetras}
          placeholder={placeholder}
          deshabilitado={deshabilitado}
          alElegir={(op) => {
            setTexto(op.etiqueta)
            onCambio?.(op.valor, op)
          }}
          // Sin valores nuevos: lo escrito sin elegir se descarta y vuelve lo que estaba elegido
          alSalir={() => setTexto(nombre)}
          alLimpiar={
            nombre
              ? () => {
                  setTexto('')
                  onCambio?.(null, null)
                }
              : undefined
          }
        />
      )}
    </Campo>
  )
}
