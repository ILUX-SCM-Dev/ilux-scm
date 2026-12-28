import { afterEach, describe, expect, it, vi } from 'vitest'
import { CACHE_LOGO, guardarLogoAlInstalar } from './cacheLogo.js'

const URL_LOGO = '/api/configuracion/logo/?v=abc123'

describe('logo sin señal (AUD-92)', () => {
  afterEach(() => {
    delete navigator.serviceWorker
    vi.unstubAllGlobals()
  })

  it('guarda solo el logo, solo si llegó bien y una sola vez', () => {
    const guarda = (ruta) => CACHE_LOGO.urlPattern.test('https://scm.ejemplo' + ruta)
    expect(guarda(URL_LOGO)).toBe(true)
    for (const otra of ['/api/configuracion/logo/', '/api/configuracion/publica/', '/api/yo/', '/api/solicitudes/?v=1'])
      expect(guarda(otra)).toBe(false)
    expect(CACHE_LOGO.options.cacheableResponse.statuses).toEqual([200])
    expect(CACHE_LOGO.options.expiration.maxEntries).toBe(1)
  })

  it('en la primera visita lo vuelve a pedir cuando el service worker queda listo', () => {
    const sw = new EventTarget()
    Object.defineProperty(navigator, 'serviceWorker', { value: sw, configurable: true })
    const pedir = vi.fn(() => Promise.resolve())
    vi.stubGlobal('fetch', pedir)
    guardarLogoAlInstalar(URL_LOGO)
    expect(pedir).not.toHaveBeenCalled()
    sw.dispatchEvent(new Event('controllerchange'))
    expect(pedir).toHaveBeenCalledWith(URL_LOGO)
    sw.controller = {}
    guardarLogoAlInstalar(URL_LOGO)
    sw.dispatchEvent(new Event('controllerchange'))
    expect(pedir).toHaveBeenCalledTimes(1)
  })
})
