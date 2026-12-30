import { useApp } from '../contexto.jsx'
import OpcionesObra from './OpcionesObra.jsx'
import { useArchivados } from './useArchivados.js'

// #170: proyecto, cliente y fechas de creación para las listas de solicitudes. Las listas salen de la copia de los
// maestros (proyectos y clientes vigentes) y, con `conArchivados`, los archivados en su grupo (AUD-138)
export default function CamposFiltro({ f, cambiar, conCliente = true, conFechas = true, conArchivados = false }) {
  const { maestros } = useApp()
  const archivados = useArchivados(conArchivados)
  const set = (k) => (e) => cambiar({ ...f, [k]: e.target.value })
  return (
    <>
      <label>
        Proyecto
        <select value={f.proyecto} onChange={set('proyecto')}>
          <OpcionesObra vigentes={maestros.proyectos} archivados={archivados.proyectos} />
        </select>
      </label>
      {conCliente && (
        <label>
          Cliente
          <select value={f.cliente} onChange={set('cliente')}>
            <OpcionesObra vigentes={maestros.clientes} archivados={archivados.clientes} />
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
