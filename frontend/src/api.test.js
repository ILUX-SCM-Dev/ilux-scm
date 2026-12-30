import { afterEach, describe, expect, it, vi } from 'vitest'
import { api, ApiError, descargar } from './api.js'

// AUD-01: el código del servidor llega intacto a quien maneja el error
function respuesta(status, cuerpo) {
  return Promise.resolve(
    new Response(JSON.stringify(cuerpo), { status, headers: { 'content-type': 'application/json' } }),
  )
}

describe('ApiError conserva el código del servidor', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('409 en_proceso', async () => {
    vi.stubGlobal('fetch', () => respuesta(409, { detail: 'Se está procesando', codigo: 'en_proceso' }))
    const e = await api.accion({ id: 'u1', ruta: '/x/', metodo: 'POST', datos: {} }).catch((x) => x)
    expect(e).toBeInstanceOf(ApiError)
    expect([e.status, e.codigo, e.message]).toEqual([409, 'en_proceso', 'Se está procesando'])
  })

  it('400 con errores por campo', async () => {
    vi.stubGlobal('fetch', () =>
      respuesta(400, { detail: 'x', codigo: 'validacion', errores: { proyecto: ['falta'] } }),
    )
    const e = await api.post('/x/', {}).catch((x) => x)
    expect([e.codigo, e.errores]).toEqual(['validacion', { proyecto: ['falta'] }])
  })

  it('sin red: status 0 y sin código', async () => {
    vi.stubGlobal('fetch', () => Promise.reject(new TypeError('Failed to fetch')))
    const e = await api.get('/x/').catch((x) => x)
    expect([e.status, e.codigo, e.sinConexion]).toEqual([0, '', true])
  })

  it('AUD-143: si el sistema falla sin explicar, dice qué hacer, sin números ni «servidor»', async () => {
    vi.stubGlobal('fetch', () =>
      Promise.resolve(new Response('<h1>Server Error</h1>', { status: 500, headers: { 'content-type': 'text/html' } })),
    )
    for (const falla of [api.get('/x/'), descargar('/x/pdf/')]) {
      const e = await falla.catch((x) => x)
      expect(e.status).toBe(500)
      expect(e.message).toBe(
        'Algo falló en el sistema. Espera un momento y vuelve a intentarlo. Si sigue igual, avísale al administrador.',
      )
    }
  })

  it('la acción viaja con su UUID como Idempotency-Key y la hora del celular', async () => {
    const f = vi.fn(() => respuesta(201, {}))
    vi.stubGlobal('fetch', f)
    await api.accion({ id: 'u9', ruta: '/x/', metodo: 'POST', datos: { a: 1 }, creada: '2027-01-01T10:00:00Z' })
    expect(f.mock.calls[0][1].headers).toMatchObject({
      'Idempotency-Key': 'u9',
      'X-Fecha-Dispositivo': '2027-01-01T10:00:00Z',
    })
  })
})
