import { useEffect, useState } from 'react'
import { guardarLogoAlInstalar } from '../cacheLogo.js'

// Logo o nombre de la empresa (#63). Sale de la configuración, nunca de un archivo fijo de un cliente (D20).
// AUD-86: si la imagen no llega (sin señal, 429…), sale el nombre. Se vuelve a intentar con otro logo o al volver la señal
export default function Marca({ empresa, className = '' }) {
  const nombre = empresa?.nombre || 'SCM'
  const url = empresa?.tiene_logo ? `/api/configuracion/logo/?v=${empresa.logo || empresa.version}` : ''
  const [fallo, setFallo] = useState('')
  useEffect(() => {
    const otraVez = () => setFallo('')
    window.addEventListener('online', otraVez)
    return () => window.removeEventListener('online', otraVez)
  }, [])
  useEffect(() => guardarLogoAlInstalar(url), [url])
  if (url && fallo !== url)
    return <img key={url} className={className} src={url} alt={nombre} onError={() => setFallo(url)} />
  return (
    <span className={`marca-texto ${className}`.trim()} title={nombre}>
      {nombre}
    </span>
  )
}
