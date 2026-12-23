// #170: los filtros de las listas de solicitudes que van a la API tal cual (q, proyecto, cliente, desde, hasta).
// El estado y la cotización los arma cada pantalla. La API valida y solo acota lo que el perfil ya ve (D12)
export const FILTROS_VACIOS = { q: '', proyecto: '', cliente: '', desde: '', hasta: '' }

export function ponerFiltros(p, f) {
  Object.entries(f).forEach(([k, v]) => {
    const t = String(v).trim()
    if (t) p.set(k, t)
  })
  return p
}

export const hayFiltros = (f) => Object.values(f).some((v) => String(v).trim() !== '')
