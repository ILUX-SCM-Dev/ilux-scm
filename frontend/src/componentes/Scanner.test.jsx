import { act, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { fallaDe, pasosPermiso } from './fallasCamara.js'

// jsdom no tiene cámara: el lector de mentira abre o falla como el de verdad (rechaza con un texto)
const { lector } = vi.hoisted(() => ({
  lector: { start: vi.fn(), stop: vi.fn(async () => {}), clear: vi.fn(), isScanning: false },
}))
vi.mock('html5-qrcode', () => ({
  Html5Qrcode: function () {
    return lector
  },
  Html5QrcodeSupportedFormats: {},
}))
const { default: Scanner } = await import('./Scanner.jsx')
const texto = (nombre) => `Error getting userMedia, error = ${nombre}: Requested device not found`

let consola
beforeEach(() => {
  vi.clearAllMocks()
  window.isSecureContext = true
  consola = vi.spyOn(console, 'warn').mockImplementation(() => {})
})
afterEach(() => consola.mockRestore())

it.each([
  ['NotAllowedError', 'La app no tiene permiso para usar la cámara'],
  ['NotFoundError', 'No encontramos una cámara'],
  ['NotReadableError', 'Otra app está usando la cámara'],
  ['RaroError', 'No se pudo abrir la cámara'],
])('AUD-140: con %s dice «%s», sin el recuadro negro ni el detalle técnico', async (nombre, titulo) => {
  lector.start.mockRejectedValue(texto(nombre))
  const { container } = render(<Scanner onCodigo={vi.fn()} onCerrar={vi.fn()} />)
  expect(await screen.findByRole('alert')).toHaveTextContent(titulo)
  expect(container.querySelector('#lector-camara')).toBeNull()
  expect(container).not.toHaveTextContent(/Error|userMedia|device/)
  expect(consola).toHaveBeenCalledWith('Cámara:', texto(nombre)) // queda para quien da soporte
})

it('sin https lo dice y no intenta abrirla', () => {
  window.isSecureContext = false
  const { container } = render(<Scanner onCodigo={vi.fn()} onCerrar={vi.fn()} />)
  expect(screen.getByRole('alert')).toHaveTextContent(/tiene que empezar por https.*Avísale al administrador/)
  expect(container).not.toHaveTextContent(/npm|localhost/)
  expect(lector.start).not.toHaveBeenCalled()
})

it('«Intentar otra vez» la vuelve a pedir y, si abre, lee el código', async () => {
  lector.start.mockRejectedValueOnce(texto('NotAllowedError')).mockResolvedValue()
  const leido = vi.fn()
  const { container } = render(<Scanner onCodigo={leido} onCerrar={vi.fn()} />)
  await userEvent.click(await screen.findByRole('button', { name: 'Intentar otra vez' }))
  await waitFor(() => expect(lector.start).toHaveBeenCalledTimes(2))
  expect(screen.queryByRole('alert')).toBeNull()
  expect(container.querySelector('#lector-camara')).not.toBeNull()
  act(() => lector.start.mock.lastCall[2]('100'))
  expect(leido).toHaveBeenCalledWith('100')
})

it('los pasos del permiso son los del celular que tiene; si no se sabe, los dos', () => {
  const cuales = (agente) => pasosPermiso(agente).map(([c]) => c)
  expect(cuales('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)')).toEqual(['En iPhone'])
  expect(cuales('Mozilla/5.0 (Linux; Android 15; Pixel 8)')).toEqual(['En Android'])
  expect(cuales('Mozilla/5.0 (X11; Linux x86_64)')).toEqual(['En Android', 'En iPhone'])
})

it('reconoce el error también cuando llega como objeto del navegador', () => {
  expect(fallaDe({ name: 'NotAllowedError', message: 'Permission denied' })).toBe('permiso')
  expect(fallaDe('Camera streaming not supported by the browser.')).toBe('https')
  expect(fallaDe(undefined)).toBe('otra')
})
