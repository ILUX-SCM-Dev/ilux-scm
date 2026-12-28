import { formatearEntero } from '../formato.js'
import { fmtDia } from '../util.js'

const SERIES = [
  ['enviadas', 'Solicitudes enviadas'],
  ['recibidas', 'Remisiones recibidas'],
]
const ddmm = (iso) => fmtDia(iso).slice(0, 5)

// Barras por semana con su valor escrito. Para el lector de pantalla son una tabla: la gráfica es solo visual
export default function Semanas({ semanas }) {
  const mayor = Math.max(1, ...semanas.flatMap((s) => SERIES.map(([k]) => s[k])))
  const rango = (s) => (s.desde === s.hasta ? ddmm(s.desde) : `${ddmm(s.desde)} a ${ddmm(s.hasta)}`)
  return (
    <figure className="semanas">
      <figcaption>
        Por semana
        <span className="leyenda" aria-hidden="true">
          {SERIES.map(([k, nombre]) => (
            <span key={k}>
              <i className={`muestra-${k}`} /> {nombre}
            </span>
          ))}
        </span>
      </figcaption>
      <div className="semanas-barras" aria-hidden="true">
        {semanas.map((s) => (
          <div key={s.desde} className="semana">
            <div className="semana-par">
              {SERIES.map(([k]) => (
                <div key={k} className="semana-barra">
                  <span>{formatearEntero(s[k])}</span>
                  <i className={`muestra-${k}`} style={{ height: `${(s[k] / mayor) * 100}px` }} />
                </div>
              ))}
            </div>
            <small>{rango(s)}</small>
          </div>
        ))}
      </div>
      <table className="oculto-visual">
        <caption>Solicitudes enviadas y remisiones recibidas por semana</caption>
        <thead>
          <tr>
            <th scope="col">Semana</th>
            {SERIES.map(([k, nombre]) => (
              <th key={k} scope="col">
                {nombre}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {semanas.map((s) => (
            <tr key={s.desde}>
              <th scope="row">{rango(s)}</th>
              {SERIES.map(([k]) => (
                <td key={k}>{s[k]}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  )
}
