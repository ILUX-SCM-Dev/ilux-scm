import { useEffect, useState } from 'react'
import { CampoEntero, CampoFecha, Campo, ListaBusqueda } from '../componentes/campos/index.js'
import Icono from '../componentes/Icono.jsx'
import { hoy } from '../formato.js'
import { fmtFecha } from '../util.js'
import { clienteDe, opcionesProyecto, TIPOS_SOLICITUD } from './formulario.js'

// §6.1 Información general del servicio (#28). `form` y `cambiar(parcial)` vienen del formulario completo.
export default function InfoGeneral({ form, cambiar, proyectos, solicitante, online }) {
  // Fecha y hora de la solicitud: automáticas y en un mismo renglón; corren mientras se llena
  const [ahora, setAhora] = useState(() => new Date())
  useEffect(() => {
    const t = setInterval(() => setAhora(new Date()), 30000)
    return () => clearInterval(t)
  }, [])

  const opciones = opcionesProyecto(proyectos)
  const cliente = clienteDe(form.proyecto, proyectos)
  const sinLista = proyectos.length === 0

  function actividad(i, texto) {
    const lista = [...form.actividades]
    lista[i] = texto
    cambiar({ actividades: lista })
  }

  return (
    <section className="card stack" aria-labelledby="sec-general">
      <h2 id="sec-general">Información general del servicio</h2>

      <div className="grid2">
        <div className="campo">
          <span className="campo-etiqueta">Fecha y hora de la solicitud</span>
          <p className="dato-fijo" data-testid="fecha-solicitud">
            {fmtFecha(ahora.toISOString())}
          </p>
        </div>
        <div className="campo">
          <span className="campo-etiqueta">Solicitante</span>
          <p className="dato-fijo">{solicitante}</p>
        </div>
      </div>

      <div className="grid2">
        <ListaBusqueda
          etiqueta="Proyecto"
          requerido
          opciones={opciones}
          valor={form.proyecto}
          onCambio={(v) => cambiar({ proyecto: v })}
          placeholder="Escribe el nombre, número o cliente…"
          ayuda={
            sinLista
              ? online
                ? 'No hay proyectos activos. La líder de servicios o el administrador los crea en Gestión.'
                : 'Sin señal y sin la lista de proyectos en este celular: ábrela con señal una vez.'
              : '¿No aparece? La líder de servicios o el administrador lo crea en Gestión.'
          }
        />
        <div className="campo">
          <span className="campo-etiqueta">Cliente</span>
          <p className="dato-fijo" data-testid="cliente">
            {cliente || <span className="muted">Se llena al elegir el proyecto</span>}
          </p>
        </div>
      </div>

      <div className="grid2">
        <CampoFecha
          etiqueta="Fecha requerida"
          requerido
          valor={form.fecha_requerida}
          min={hoy()}
          onCambio={(v) => cambiar({ fecha_requerida: v })}
        />
        <CampoEntero
          etiqueta="Número de servicio"
          destacado
          min={1}
          max={999999999999}
          valor={form.numero_servicio}
          onCambio={(v) => cambiar({ numero_servicio: v })}
        />
        <CampoEntero
          etiqueta="Número de cotización interna"
          min={1}
          max={999999999999}
          valor={form.numero_cotizacion_interna}
          onCambio={(v) => cambiar({ numero_cotizacion_interna: v })}
        />
      </div>

      <fieldset className="stack-sm grupo-solicitud">
        <legend className="campo-etiqueta">Tipo de solicitud</legend>
        <div className="fila-izq">
          {TIPOS_SOLICITUD.map(([k, texto]) => (
            <label className="check" key={k}>
              <input type="checkbox" checked={form[k]} onChange={(e) => cambiar({ [k]: e.target.checked })} />
              {texto}
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset className="stack-sm grupo-solicitud">
        <legend className="campo-etiqueta">Actividades</legend>
        <ol className="actividades">
          {form.actividades.map((texto, i) => (
            <li key={i} className="fila-izq">
              <input aria-label={`Actividad ${i + 1}`} value={texto} onChange={(e) => actividad(i, e.target.value)} />
              {form.actividades.length > 1 && (
                <button
                  type="button"
                  className="btn btn-sec"
                  aria-label={`Quitar actividad ${i + 1}`}
                  onClick={() => cambiar({ actividades: form.actividades.filter((_, j) => j !== i) })}
                >
                  Quitar
                </button>
              )}
            </li>
          ))}
        </ol>
        <div>
          <button
            type="button"
            className="btn btn-sec"
            onClick={() => cambiar({ actividades: [...form.actividades, ''] })}
          >
            <Icono n="mas" size={18} /> Agregar actividad
          </button>
        </div>
      </fieldset>

      <Campo etiqueta="Observaciones">
        {(a) => (
          <textarea
            {...a}
            rows={5}
            value={form.observaciones}
            onChange={(e) => cambiar({ observaciones: e.target.value })}
          />
        )}
      </Campo>
    </section>
  )
}
