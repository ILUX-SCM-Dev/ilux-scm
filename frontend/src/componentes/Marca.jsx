// Logo o nombre de la empresa (#63). Sale de la configuración, nunca de un archivo fijo de un cliente (D20).
export default function Marca({ empresa, className = '' }) {
  const nombre = empresa?.nombre || 'SCM'
  if (empresa?.tiene_logo)
    return <img className={className} src={`/api/configuracion/logo/?v=${empresa.version}`} alt={nombre} />
  return <span className={`marca-texto ${className}`.trim()}>{nombre}</span>
}
