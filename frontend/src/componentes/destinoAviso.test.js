import { describe, expect, it } from 'vitest'
import { destinoAviso } from './destinoAviso.js'

// #55: la campana y la bandeja llevan al mismo lugar
describe('destinoAviso', () => {
  const puede = (lista) => (a) => lista.includes(a)
  it('los avisos de solicitudes y de remisiones llevan a la solicitud de quien la puede ver', () => {
    expect(destinoAviso({ tipo: 'remision.recibida_novedades', objeto_id: 's1' }, puede(['solicitud.crear']))).toBe(
      '/solicitudes/s1',
    )
    expect(destinoAviso({ tipo: 'solicitud.enviada', objeto_id: 's2' }, puede(['solicitud.ver_todas']))).toBe(
      '/solicitudes/s2',
    )
  })
  it('el aviso de autorizada de quien hizo la solicitud lleva a su solicitud (#174)', () => {
    expect(
      destinoAviso({ tipo: 'solicitud.autorizada_solicitante', objeto_id: 's3' }, puede(['solicitud.crear'])),
    ).toBe('/solicitudes/s3')
  })
  it('sin un perfil que vea solicitudes, o con otro tipo de aviso, no lleva a ningún lado', () => {
    expect(destinoAviso({ tipo: 'solicitud.enviada', objeto_id: 's2' }, puede([]))).toBeNull()
    expect(destinoAviso({ tipo: 'catalogo.cambio', objeto_id: '*' }, puede(['solicitud.crear']))).toBeNull()
  })
})
