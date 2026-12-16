// Estado del formulario de solicitud (#28) y cómo se convierte en lo que espera la API (#27).
// Guardar en el servidor y enviar a la líder llegan con #31.
// Mientras se llena, el formulario se guarda en este celular (IndexedDB) para no perder nada sin señal (D11).
// Al cerrar sesión se borra con el resto de la copia local (D25).
import { guardarDato, leerDato } from '../sinconexion/almacen.js'
import { uuid } from '../util.js'

export const TIPOS_SOLICITUD = [
  ['tipo_material', 'Material'],
  ['tipo_herramientas', 'Herramientas'],
  ['tipo_equipo_seguridad', 'Equipo de seguridad'],
  ['tipo_cotizacion', 'Cotización'],
]

// Mismos códigos que Solicitud.Horario en el backend
export const HORARIOS = [
  ['DIURNO', 'Diurno'],
  ['NOCTURNO', 'Nocturno'],
]

export function solicitudVacia(ahora = new Date()) {
  return {
    id: uuid(), // el mismo UUID irá al servidor: reenviar no duplica (D11)
    creada: ahora.toISOString(),
    proyecto: null,
    fecha_requerida: null,
    numero_servicio: null,
    numero_cotizacion_interna: null,
    tipo_material: false,
    tipo_herramientas: false,
    tipo_equipo_seguridad: false,
    tipo_cotizacion: false,
    actividades: [''],
    observaciones: '',
    // { material, codigo, nombre, unidad, admite_decimales, cantidad } (#29). Código, nombre y unidad se copian
    // al agregar para mostrarlos aunque el catálogo cambie; al servidor solo va material y cantidad
    elementos: [],
    // Información operativa (#30). null = sin responder todavía
    tecnicos: null,
    auxiliares: null,
    horas: null,
    dias: null,
    horario: '',
    vehiculo_empresa: null,
    viaticos: null,
    // Lo que sabe el celular del servidor (#31). version null = todavía no existe allá (ni en la cola)
    version: null,
    numero: null,
    estado: 'EN_ELABORACION',
    devoluciones: [],
    sinGuardar: false, // hay cambios que no se han mandado (ni puesto en la cola)
  }
}

// Una solicitud que viene de la API (borrador o devuelta) -> estado del formulario
export function desdeApi(s, catalogo = []) {
  const porId = new Map(catalogo.map((m) => [m.id, m]))
  const num = (v) => (v === null || v === undefined || v === '' ? null : Number(v))
  return {
    ...solicitudVacia(),
    id: s.id,
    creada: s.creada_en,
    proyecto: s.proyecto,
    fecha_requerida: s.fecha_requerida,
    numero_servicio: num(s.numero_servicio),
    numero_cotizacion_interna: /^\d+$/.test(s.numero_cotizacion_interna || '')
      ? Number(s.numero_cotizacion_interna)
      : null,
    ...Object.fromEntries(TIPOS_SOLICITUD.map(([k]) => [k, Boolean(s[k])])),
    actividades: s.actividades?.length ? [...s.actividades] : [''],
    observaciones: s.observaciones || '',
    elementos: (s.elementos || []).map((e) => ({
      material: e.material,
      codigo: e.codigo,
      nombre: e.nombre,
      unidad: e.unidad,
      admite_decimales: porId.get(e.material)?.admite_decimales ?? true,
      cantidad: Number(e.cantidad),
    })),
    tecnicos: num(s.tecnicos),
    auxiliares: num(s.auxiliares),
    horas: num(s.horas),
    dias: num(s.dias),
    horario: s.horario || '',
    vehiculo_empresa: s.vehiculo_empresa,
    viaticos: s.viaticos,
    version: s.version,
    numero: s.numero,
    estado: s.estado,
    devoluciones: s.devoluciones || [],
    sinGuardar: false,
  }
}

// Lo que falta para poder enviar (el servidor lo vuelve a revisar, AUD-05). Un borrador puede guardarse así
export function faltantes(f) {
  const r = []
  if (!f.proyecto) r.push('el proyecto')
  if (!f.fecha_requerida) r.push('la fecha requerida')
  if (!f.elementos?.length) r.push('al menos un elemento')
  return r
}

// Opciones del buscador de elementos (#29, D17): se busca por nombre o por código, sin tildes ni mayúsculas
export function opcionesMaterial(catalogo = []) {
  return catalogo.map((m) => ({ valor: m.id, etiqueta: m.nombre, detalle: `${m.codigo} · ${m.unidad}` }))
}

// Opciones de la lista de proyectos (D21): solo los activos de la copia local, con número y cliente para buscar
export function opcionesProyecto(proyectos = []) {
  return proyectos.map((p) => ({
    valor: p.id,
    etiqueta: p.nombre,
    detalle: [p.codigo, p.cliente_nombre].filter(Boolean).join(' · '),
  }))
}

// Cliente que se llena solo al elegir el proyecto (P9)
export function clienteDe(proyectoId, proyectos = []) {
  return proyectos.find((p) => p.id === proyectoId)?.cliente_nombre || ''
}

// Cuerpo para POST/PATCH /api/solicitudes/ (sin version: la pone quien guarda, #31)
export function aPayload(f) {
  return {
    id: f.id,
    proyecto: f.proyecto,
    fecha_requerida: f.fecha_requerida,
    numero_servicio: f.numero_servicio,
    // En la base es texto (puede traer ceros o letras en el futuro); en pantalla se escribe como entero
    numero_cotizacion_interna: f.numero_cotizacion_interna == null ? '' : String(f.numero_cotizacion_interna),
    ...Object.fromEntries(TIPOS_SOLICITUD.map(([k]) => [k, Boolean(f[k])])),
    // Se enumeran solas por su orden; las vacías no se mandan
    actividades: f.actividades.map((a) => a.trim()).filter(Boolean),
    observaciones: f.observaciones, // tal cual: conserva saltos de línea y espacios
    // Cantidad como texto con punto decimal, como la espera la API ("12.5")
    elementos: (f.elementos || []).map((e) => ({
      material: e.material,
      cantidad: String(e.cantidad),
      observacion: '',
    })),
    tecnicos: f.tecnicos ?? null,
    auxiliares: f.auxiliares ?? null,
    horas: f.horas == null ? null : String(f.horas), // "1.5": la API lo espera con punto
    dias: f.dias ?? null,
    horario: f.horario || '',
    // En la base son Sí/No; sin responder se guarda como No
    vehiculo_empresa: f.vehiculo_empresa === true,
    viaticos: f.viaticos === true,
  }
}

const clave = (usuarioId) => `solicitud_en_curso_${usuarioId}`

export async function leerEnCurso(usuarioId) {
  try {
    return await leerDato(clave(usuarioId))
  } catch {
    return null
  }
}

// Lanza si IndexedDB falla: quien la llama decide qué hacer (AUD-11)
export async function borrarEnCurso(usuarioId) {
  await guardarDato(clave(usuarioId), null)
}

export async function guardarEnCurso(usuarioId, form) {
  try {
    await guardarDato(clave(usuarioId), form)
  } catch {
    /* sin IndexedDB: el formulario vive solo en la pantalla */
  }
}
