// Filtros del Excel consolidado (#53) → parámetros de la URL: solo los llenos; los materiales, por su id.
export function parametros(f, materiales) {
  const p = new URLSearchParams()
  for (const [k, v] of Object.entries(f)) if (String(v).trim()) p.set(k, String(v).trim())
  if (materiales.length) p.set('materiales', materiales.map((m) => m.id).join(','))
  const q = p.toString()
  return q ? '?' + q : ''
}
