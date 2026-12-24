import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { agrupar } from './agrupar.js'

const pasar = (ms) => vi.advanceTimersByTimeAsync(ms)

describe('agrupar (AUD-73)', () => {
  beforeEach(() => {
    vi.useFakeTimers()
  })
  afterEach(() => {
    vi.useRealTimers()
  })

  it('el primero recarga ya; los que siguen, juntos en una sola', async () => {
    const recargar = vi.fn().mockResolvedValue()
    const pedir = agrupar(recargar, 2000)
    for (let i = 0; i < 20; i++) pedir()
    expect(recargar).toHaveBeenCalledTimes(1)
    await pasar(2000)
    expect(recargar).toHaveBeenCalledTimes(2)
    await pasar(10000)
    expect(recargar).toHaveBeenCalledTimes(2) // sin avisos nuevos no se sigue pidiendo
    pedir()
    expect(recargar).toHaveBeenCalledTimes(3) // y uno suelto no espera
  })

  it('lo que llega durante una recarga lenta no se pierde', async () => {
    let terminar
    const recargar = vi.fn(() => new Promise((r) => (terminar = r)))
    const pedir = agrupar(recargar, 2000)
    pedir()
    await pasar(30000) // el celular va lento: la primera sigue bajando
    pedir()
    expect(recargar).toHaveBeenCalledTimes(1)
    terminar()
    await pasar(2000)
    expect(recargar).toHaveBeenCalledTimes(2)
  })

  it('una recarga que falla no traba las siguientes', async () => {
    const recargar = vi.fn().mockRejectedValue(new Error('sin señal'))
    const pedir = agrupar(recargar, 2000)
    pedir()
    pedir()
    await pasar(2000)
    expect(recargar).toHaveBeenCalledTimes(2)
  })

  it('al cancelar no queda ninguna pendiente', async () => {
    const recargar = vi.fn().mockResolvedValue()
    const pedir = agrupar(recargar, 2000)
    pedir()
    pedir()
    pedir.cancelar()
    await pasar(5000)
    pedir()
    expect(recargar).toHaveBeenCalledTimes(1)
  })
})
