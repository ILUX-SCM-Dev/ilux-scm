import { expect, it } from 'vitest'
import { nombreDispositivo } from './dispositivo.js'

const FIN = 'AppleWebKit/537.36 (KHTML, like Gecko)'
it.each([
  ['Computador Linux, Chrome', `Mozilla/5.0 (X11; Linux x86_64) ${FIN} Chrome/126.0.0.0 Safari/537.36`],
  ['Celular Android, Chrome', `Mozilla/5.0 (Linux; Android 14; K) ${FIN} Chrome/126.0.0.0 Mobile Safari/537.36`],
  ['Tableta Android, Chrome', `Mozilla/5.0 (Linux; Android 14; K) ${FIN} Chrome/126.0.0.0 Safari/537.36`],
  ['Computador Windows, Edge', `Mozilla/5.0 (Windows NT 10.0) ${FIN} Chrome/126.0.0.0 Safari/537.36 Edg/126.0`],
  ['Computador Windows, Firefox', 'Mozilla/5.0 (Windows NT 10.0; rv:127.0) Gecko/20100101 Firefox/127.0'],
  ['iPhone, Safari', `Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) ${FIN} Version/17.5 Mobile Safari/604.1`],
  ['Computador Mac, Safari', `Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) ${FIN} Version/17.5 Safari/605.1.15`],
  ['curl/8.6', 'curl/8.6'],
  ['', undefined],
])('AUD-143: «%s»', (nombre, texto) => {
  expect(nombreDispositivo(texto)).toBe(nombre)
})
