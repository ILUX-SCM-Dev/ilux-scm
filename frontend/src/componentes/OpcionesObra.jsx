// Las opciones de un filtro de proyecto o de cliente: los vigentes y, aparte, los archivados
export default function OpcionesObra({ vigentes = [], archivados = [] }) {
  const opcion = (x) => (
    <option key={x.id} value={x.id}>
      {x.nombre}
    </option>
  )
  // La copia de los vigentes puede tardar un momento en saber que uno se archivó
  const aparte = archivados.filter((x) => !vigentes.some((v) => v.id === x.id))
  return (
    <>
      <option value="">Todos</option>
      {vigentes.map(opcion)}
      {aparte.length > 0 && <optgroup label="Archivados">{aparte.map(opcion)}</optgroup>}
    </>
  )
}
