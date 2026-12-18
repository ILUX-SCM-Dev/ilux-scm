// Filas del componente Elementos para preparar y modificar una remisión (#40, #44)
export const aFilas = (elementos) =>
  elementos.map((e) => ({
    material: e.material,
    codigo: e.codigo,
    nombre: e.nombre,
    unidad: e.unidad,
    admite_decimales: e.admite_decimales,
    cantidad: Number(e.cantidad),
    observacion: e.observacion || '',
  }))

export const aEnvio = (filas) =>
  filas.map((e) => ({ material: e.material, cantidad: String(e.cantidad), observacion: e.observacion || '' }))

export const iguales = (a, b) => JSON.stringify(aEnvio(a)) === JSON.stringify(aEnvio(b))
