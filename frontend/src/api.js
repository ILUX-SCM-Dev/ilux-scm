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
  try {
    res = await fetch('/api' + path, { method, headers, body, credentials: 'same-origin' })
  } catch {
    throw new ApiError('Sin conexión con el servidor.', 0)
  }
  if (res.status === 401 && auth) window.dispatchEvent(new Event('ilux:sesion-vencida'))
  if (res.status === 204) return null
  const tipo = res.headers.get('content-type') || ''
  const data = tipo.includes('json') ? await res.json().catch(() => null) : null
  // Cookie CSRF ausente o vencida: se pide una nueva y se reintenta una sola vez
  if (res.status === 403 && reintento && /CSRF/.test(data?.detail || '')) {
    await prepararCsrf()
    return request(path, { method, json, form, auth, reintento: false, extra })
  }
  if (!res.ok)
    throw new ApiError(
      data?.detail || `Error del servidor (${res.status}).`,
      res.status,
      data?.codigo || '',
      data?.errores || null,
    )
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
    throw new ApiError('Sin conexión con el servidor.', 0)
  }
  if (res.status === 401) window.dispatchEvent(new Event('ilux:sesion-vencida'))
  if (!res.ok) {
    const d = await res.json().catch(() => null)
    throw new ApiError(d?.detail || `No se pudo descargar (${res.status}).`, res.status)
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
}

export async function blobUrl(path) {
  const res = await fetch('/api' + path, { credentials: 'same-origin' })
  if (!res.ok) throw new ApiError('No se pudo cargar la imagen.', res.status)
  return URL.createObjectURL(await res.blob())
}
