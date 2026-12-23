import { NOMBRES_CAMPO, valorTexto } from '../solicitudes/revisionDatos.js'

// #165 (§12): cómo se lee lo que guardó la bitácora en `cambios`. No siempre es {campo: [antes, después]}: al crear
// solo trae lo nuevo y hay campos que son listas de textos (lo que quedó pendiente, las novedades, los elementos de
// una remisión generada). Un arreglo de dos valores se muestra como «antes → después» solo cuando se sabe que lo es.
const ACCIONES_CON_PARES = new Set(['MODIFICAR', 'CONFIGURAR']) // salen de auditoria.servicios.diferencias o son [antes, después]
const CAMPOS_CON_PAR = new Set(['estado', 'conductor']) // cuando vienen como lista, siempre [antes, después]
const LISTAS = new Set(['quedo_pendiente', 'novedades']) // listas de textos, nunca un par
// Crear y eliminar guardan la foto completa: se muestra plegada para no llenar la pantalla
export const ACCIONES_CON_FOTO = new Set(['CREAR', 'ELIMINAR'])

const NOMBRES = {
  ...NOMBRES_CAMPO,
  solicitud: 'Solicitud',
  numero: 'Número',
  es_ultima: 'Última remisión',
  version: 'Versión',
  version_firmada: 'Versión firmada',
  version_desactualizada: 'Firmada sobre una versión anterior',
  conductor: 'Conductor',
  novedades: 'Novedades',
  quedo_pendiente: 'Quedó pendiente',
  firma_sha256: 'Huella de la firma',
  contenido_sha256: 'Huella del contenido',
  soporte_sha256: 'Huella del soporte',
  despues_de_la_firma: 'Soporte armado después de la firma',
  // #166: lo que guardan la solicitud al crearse, los usuarios, el catálogo, proyectos, clientes y unidades
  tipo_material: 'Material',
  tipo_herramientas: 'Herramientas',
  tipo_equipo_seguridad: 'Equipo de seguridad',
  tipo_cotizacion: 'Cotización',
  username: 'Usuario',
  first_name: 'Nombre',
  last_name: 'Apellido',
  is_active: 'Activo',
  perfil: 'Perfil',
  cedula: 'Cédula',
  codigo: 'Código',
  nombre: 'Nombre',
  grupo: 'Grupo',
  unidad: 'Unidad',
  tipo: 'Tipo',
  activo: 'Activo',
  activa: 'Activa',
  admite_decimales: 'Admite decimales',
  nit: 'NIT',
  cliente: 'Cliente',
  archivado: 'Archivado',
  siguiente: 'Próximo número',
  logo: 'Logo',
  // #175: la configuración de la empresa (CAMPOS_EMPRESA en backend/configuracion/servicios.py)
  direccion: 'Dirección',
  telefono: 'Teléfono',
  correo: 'Correo',
  color_principal: 'Color principal',
  formato_remision_codigo: 'Código del formato de la remisión',
  formato_remision_version: 'Versión del formato de la remisión',
  formato_remision_vigencia: 'Vigencia del formato de la remisión',
  formato_solicitud_codigo: 'Código del formato de la solicitud',
  formato_solicitud_version: 'Versión del formato de la solicitud',
  formato_solicitud_vigencia: 'Vigencia del formato de la solicitud',
  formato_recepcion_codigo: 'Código del formato del soporte de recepción',
  formato_recepcion_version: 'Versión del formato del soporte de recepción',
  formato_recepcion_vigencia: 'Vigencia del formato del soporte de recepción',
  prefijo_solicitud: 'Prefijo de las solicitudes',
  digitos_remision: 'Dígitos del número de remisión',
  solicitud_reinicia_anual: 'El número de solicitud vuelve a 0001 cada año',
  aprobacion_cliente_con_cotizacion: 'Con Cotización se pide la aprobación del cliente',
  remision_manual: 'Almacén puede hacer remisiones manuales otro día',
  sesion_horas: 'Horas que dura una sesión',
}

export function esPar(accion, campo, v) {
  if (!Array.isArray(v) || v.length !== 2 || LISTAS.has(campo)) return false
  if (ACCIONES_CON_PARES.has(accion) || CAMPOS_CON_PAR.has(campo)) return true
  // Preparación creada o descartada: [null, elementos] o [elementos, null]
  return v.some((x) => x === null || Array.isArray(x))
}

// Las llaves foráneas llegan como {id, texto} (auditoria.servicios._valor)
export function valor(v) {
  if (Array.isArray(v)) return v.length ? v.map(valor).join(', ') : '—'
  if (v && typeof v === 'object') return v.texto ?? JSON.stringify(v)
  return valorTexto(v)
}

const vacio = (v) => v === null || v === undefined || v === '' || (Array.isArray(v) && v.length === 0)

// [{campo, nombre, par, antes, despues, texto}] en el orden en que se guardaron. Lo vacío se omite.
// #175: en la configuración se conserva también el identificador técnico (`tecnico`), para poder rastrear el dato
export function lineasDeCambios(accion, cambios) {
  return Object.entries(cambios || {})
    .filter(([, v]) => !vacio(v))
    .map(([campo, v]) => {
      const nombre = NOMBRES[campo] || campo
      const linea = esPar(accion, campo, v)
        ? { campo, nombre, par: true, antes: valor(v[0]), despues: valor(v[1]) }
        : { campo, nombre, par: false, texto: valor(v) }
      return accion === 'CONFIGURAR' ? { ...linea, tecnico: campo } : linea
    })
}
