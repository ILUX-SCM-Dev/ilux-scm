import { useApp } from '../contexto.jsx'

// #170: proyecto, cliente y fechas de creación para las listas de solicitudes. Las listas salen de la copia de los
// maestros (proyectos y clientes vigentes); uno archivado se encuentra escribiéndolo en «Buscar»
export default function CamposFiltro({ f, cambiar, conCliente = true, conFechas = true }) {
  const { maestros } = useApp()
  const set = (k) => (e) => cambiar({ ...f, [k]: e.target.value })
  return (
    <>
      <label>
        Proyecto
        <select value={f.proyecto} onChange={set('proyecto')}>
          <option value="">Todos</option>
          {(maestros.proyectos || []).map((p) => (
            <option key={p.id} value={p.id}>
              {p.nombre}
            </option>
          ))}
        </select>
      </label>
      {conCliente && (
        <label>
          Cliente
          <select value={f.cliente} onChange={set('cliente')}>
            <option value="">Todos</option>
            {(maestros.clientes || []).map((c) => (
              <option key={c.id} value={c.id}>
                {c.nombre}
              </option>
            ))}
          </select>
        </label>
      )}
      {conFechas && (
        <>
          <label>
            Creada desde
            <input type="date" value={f.desde} max={f.hasta || undefined} onChange={set('desde')} />
          </label>
          <label>
            Hasta
            <input type="date" value={f.hasta} min={f.desde || undefined} onChange={set('hasta')} />
          </label>
        </>
      )}
    </>
  )
}
