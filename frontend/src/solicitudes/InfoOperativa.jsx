import { CampoDecimal, CampoEntero, CampoSiNo } from '../componentes/campos/index.js'
import { HORARIOS } from './formulario.js'

// §6.3 Información operativa del servicio (#30). Técnicos, auxiliares y días: enteros. Horas: con decimales (1,5).
// Sin campo "valor de viáticos" (se tachó en la reunión).
export default function InfoOperativa({ form, cambiar }) {
  return (
    <section className="card stack" aria-labelledby="sec-operativa">
      <h2 id="sec-operativa">Información operativa del servicio</h2>
      <div className="grid2">
        <CampoEntero
          etiqueta="Número de técnicos"
          min={0}
          max={999}
          valor={form.tecnicos}
          onCambio={(v) => cambiar({ tecnicos: v })}
        />
        <CampoEntero
          etiqueta="Número de auxiliares"
          min={0}
          max={999}
          valor={form.auxiliares}
          onCambio={(v) => cambiar({ auxiliares: v })}
        />
        <CampoDecimal
          etiqueta="Cantidad de horas"
          min={0}
          max={9999.99}
          ayuda="Con coma para los decimales: 1,5"
          valor={form.horas}
          onCambio={(v) => cambiar({ horas: v })}
        />
        <CampoEntero
          etiqueta="Número de días"
          min={0}
          max={999}
          valor={form.dias}
          onCambio={(v) => cambiar({ dias: v })}
        />
      </div>

      <fieldset className="campo campo-sino">
        <legend className="campo-etiqueta">Horario</legend>
        <div className="sino-opciones">
          {HORARIOS.map(([v, texto]) => (
            <label key={v} className={`sino-opcion ${form.horario === v ? 'sino-activa' : ''}`}>
              <input
                type="radio"
                name={`horario-${form.id}`}
                checked={form.horario === v}
                onChange={() => cambiar({ horario: v })}
              />
              {texto}
            </label>
          ))}
        </div>
      </fieldset>

      <div className="grid2">
        <CampoSiNo
          etiqueta="¿Requiere vehículo de la empresa?"
          valor={form.vehiculo_empresa}
          onCambio={(v) => cambiar({ vehiculo_empresa: v })}
        />
        <CampoSiNo
          etiqueta="¿Se requieren viáticos?"
          valor={form.viaticos}
          onCambio={(v) => cambiar({ viaticos: v })}
        />
      </div>
    </section>
  )
}
