// Datos y textos de la revisión de la líder (#34) y la autorización (#35); la pantalla está en Revision.jsx

// Lo que la líder puede cambiar en la revisión (CAMPOS_LIDER en el servidor)
export const CAMPOS_REVISION = [
  'elementos',
  'actividades',
  'observaciones',
  'fecha_requerida',
  'tecnicos',
  'auxiliares',
  'horas',
  'dias',
  'horario',
  'vehiculo_empresa',
  'viaticos',
]

// Otro usuario la cambió mientras tanto: la pantalla se recarga y se avisa
export function mensajeError(e) {
  if (e.codigo === 'version') return 'Alguien más cambió esta solicitud. Se cargó la versión actual: revísala de nuevo.'
  if (e.codigo === 'estado') return 'La solicitud ya cambió de estado. Se cargó la versión actual.'
  if (e.sinConexion) return 'Sin conexión: esta acción necesita señal. No se guardó nada.'
  return e.message
}

export const NOMBRES_CAMPO = {
  elementos: 'Elementos',
  actividades: 'Actividades',
  observaciones: 'Observaciones',
  fecha_requerida: 'Fecha requerida',
  tecnicos: 'Técnicos',
  auxiliares: 'Auxiliares',
  horas: 'Horas',
  dias: 'Días',
  horario: 'Horario',
  vehiculo_empresa: 'Vehículo de la empresa',
  viaticos: 'Viáticos',
  estado: 'Estado',
  proyecto: 'Proyecto',
  numero_servicio: 'Número de servicio',
  numero_cotizacion_interna: 'Cotización interna',
}

export function valorTexto(v) {
  if (v === null || v === undefined || v === '') return '—'
  if (v === true) return 'Sí'
  if (v === false) return 'No'
  if (Array.isArray(v)) return v.length ? v.join(', ') : '—'
  return String(v)
}

// Campos de la revisión cuyo valor difiere entre dos versiones (para el aviso de conflicto, AUD-20)
export function camposCambiados(antes, despues) {
  return CAMPOS_REVISION.filter((k) => JSON.stringify(antes[k] ?? null) !== JSON.stringify(despues[k] ?? null))
}
