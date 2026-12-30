import { useId } from 'react'
import { fmtFecha } from '../util.js'
import Icono from './Icono.jsx'

// AUD-122: por qué devolvieron la solicitud, imposible de pasar por alto. Es la misma caja en el detalle y al corregir.
// `devoluciones` viene de la más vieja a la más nueva: aquí va la última, y las demás quedan en el Historial.
// `propia`: la está viendo quien la pidió, que es quien la corrige.
export default function MotivoDevolucion({ devoluciones, propia }) {
  const id = useId()
  const ultima = devoluciones?.at(-1)
  if (!ultima) return null
  return (
    <section className="card motivo-devolucion" aria-labelledby={id}>
      <h2 id={id}>
        <Icono n="alerta" size={24} /> {propia ? 'Qué te pidieron corregir' : 'Qué se pidió corregir'}
      </h2>
      <p className="motivo-texto">{ultima.comentario}</p>
      <p>
        {ultima.por_nombre} la devolvió el {fmtFecha(ultima.fecha)}
      </p>
    </section>
  )
}
