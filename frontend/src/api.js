// Cliente de la API. La sesión vive en una cookie HttpOnly que pone el servidor: el JavaScript no la ve ni la guarda.
// Lo que cambia datos lleva el token CSRF (cookie csrftoken -> cabecera X-CSRFToken). Un 401 cierra la sesión.

export class ApiError extends Error {
  // `codigo`: el código estable que manda el servidor (en_proceso, version, estado, validacion...). AUD-01
  constructor(msg, status = 0, codigo = '', errores = null) {
    super(msg)
    this.status = status
    this.codigo = codigo
    this.errores = errores
    this.sinConexion = status === 0
  }
}

// Lo que se dice cuando el sistema falla y no explica por qué (AUD-143): qué hacer, sin números ni «servidor»
const FALLA =
  'Algo falló en el sistema. Espera un momento y vuelve a intentarlo. Si sigue igual, avísale al administrador.'
const SIN_SENAL = 'Sin conexión. Revisa la señal y vuelve a intentarlo.'

function leerCookie(nombre) {
  const par = document.cookie.split('; ').find((c) => c.startsWith(nombre + '='))
  return par ? decodeURIComponent(par.slice(nombre.length + 1)) : ''
}

// Deja la cookie csrftoken. Se llama al abrir la app y antes de iniciar sesión.
export async function prepararCsrf() {
  try {
    await fetch('/api/auth/csrf/', { credentials: 'same-origin' })
  } catch {
    /* sin conexión: se intentará en la siguiente petición */
  }
}

const SEGUROS = ['GET', 'HEAD', 'OPTIONS']

// AUD-21: una petición sin respuesta no se queda colgada (señal débil en obra, portal cautivo). Lecturas 20 s; lo
// que cambia datos, 30 s. Al vencer queda como "sin respuesta" (status 0, codigo 'timeout').
export const ESPERA_MS = { lectura: 20000, cambio: 30000 }

// Para qué sirve cada error (AUD-21). Solo sin respuesta del servidor se puede usar la copia local: un 403 o un 404
// son decisiones vigentes del servidor y la pantalla las respeta.
export function clasificar(e) {
  if (!(e instanceof ApiError)) return 'desconocido'
  if (e.codigo === 'timeout') return 'tiempo'
  if (e.status === 0) return 'sin_conexion'
  if (e.status === 401) return 'sesion'
  if (e.status === 403) return 'permiso'
  if (e.status === 404) return 'no_existe'
  if (e.status === 409) return 'conflicto'
  if (e.status === 400) return 'validacion'
  if (e.status === 408 || e.status === 429 || e.status >= 500) return 'servidor'
  return 'otro'
}

export const usarCopiaLocal = (e) => ['sin_conexion', 'tiempo', 'servidor'].includes(clasificar(e))

async function request(path, { method = 'GET', json, form, auth = true, reintento = true, extra = {} } = {}) {
  const headers = { ...extra }
  // Se lee en cada petición porque el servidor cambia el token al iniciar sesión
  if (!SEGUROS.includes(method)) headers['X-CSRFToken'] = leerCookie('csrftoken')
  let body
  if (json !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(json)
  } else if (form) body = form
  let res
  const corte = new AbortController()
  const espera = form
    ? null
    : setTimeout(() => corte.abort(), SEGUROS.includes(method) ? ESPERA_MS.lectura : ESPERA_MS.cambio)
  try {
    res = await fetch('/api' + path, { method, headers, body, credentials: 'same-origin', signal: corte.signal })
  } catch {
    if (corte.signal.aborted)
      throw new ApiError(
        SEGUROS.includes(method)
          ? 'El sistema no respondió a tiempo. Vuelve a intentarlo.'
          : 'El sistema no respondió a tiempo. Puede que se haya guardado: vuelve a cargar antes de repetirlo.',
        0,
        'timeout',
      )
    throw new ApiError(SIN_SENAL, 0)
  } finally {
    if (espera) clearTimeout(espera)
  }
  if (res.status === 401 && auth) window.dispatchEvent(new Event('ilux:sesion-vencida'))
  if (res.status === 204) return null
  const tipo = res.headers.get('content-type') || ''
  let llego = tipo.includes('json')
  const data = llego ? await res.json().catch(() => ((llego = false), null)) : null
  // La API siempre contesta JSON. Un «200» con otra cosa es la página del wifi que pide entrar (o una respuesta a
  // medias): no se guardó nada, así que vale como no tener señal y la cola conserva la acción (AUD-143)
  if (res.ok && !llego) throw new ApiError(SIN_SENAL, 0)
  // Cookie CSRF ausente o vencida: se pide una nueva y se reintenta una sola vez
  if (res.status === 403 && reintento && /CSRF/.test(data?.detail || '')) {
    await prepararCsrf()
    return request(path, { method, json, form, auth, reintento: false, extra })
  }
  if (!res.ok) throw new ApiError(data?.detail || FALLA, res.status, data?.codigo || '', data?.errores || null)
  return data
}

export const api = {
  get: (p) => request(p),
  post: (p, json = {}) => request(p, { method: 'POST', json }),
  patch: (p, json) => request(p, { method: 'PATCH', json }),
  del: (p) => request(p, { method: 'DELETE' }),
  upload: (p, form) => request(p, { method: 'POST', form }),
  reemplazar: (p, form) => request(p, { method: 'PUT', form }),
  publico: (p) => request(p, { auth: false }),
  // Acción de la cola sin conexión (#25): su UUID viaja como Idempotency-Key para que un reenvío no la repita
  // La hora real en que se hizo la acción en el celular va a la bitácora (D11)
  accion: (a) =>
    request(a.ruta, {
      method: a.metodo,
      json: a.datos,
      extra: { 'Idempotency-Key': a.id, ...(a.creada ? { 'X-Fecha-Dispositivo': a.creada } : {}) },
    }),
}

// Descarga un archivo protegido (PDF / Excel). La cookie de sesión viaja sola.
export async function descargar(path, nombreSugerido = 'archivo') {
  let res
  try {
    res = await fetch('/api' + path, { credentials: 'same-origin' })
  } catch {
    throw new ApiError(SIN_SENAL, 0)
  }
  if (res.status === 401) window.dispatchEvent(new Event('ilux:sesion-vencida'))
  if (res.ok && (res.headers.get('content-type') || '').includes('html')) throw new ApiError(SIN_SENAL, 0) // la página del wifi, no el documento (AUD-143)
  if (!res.ok) {
    const d = await res.json().catch(() => null)
    throw new ApiError(d?.detail || FALLA, res.status)
  }
  const cd = res.headers.get('content-disposition') || ''
  const m = /filename="?([^";]+)"?/.exec(cd)
  const blob = await res.blob()
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = m ? m[1] : nombreSugerido
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 10000)
  return { acotado: res.headers.get('x-excel-acotado') === '1' } // el Excel no trae todo (AUD-57)
}

export async function blobUrl(path) {
  const res = await fetch('/api' + path, { credentials: 'same-origin' })
  if (!res.ok) throw new ApiError('No se pudo cargar la imagen.', res.status)
  return URL.createObjectURL(await res.blob())
}
