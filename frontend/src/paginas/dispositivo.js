// «Mozilla/5.0 (X11; Linux x86_64)…» no le dice nada a nadie: «Computador Linux, Chrome» sí (AUD-143). El orden
// importa: Edge y Opera también dicen «Chrome», y Chrome también dice «Safari». Lo que no se reconoce queda igual.
const EQUIPOS = [
  [/iPhone/, 'iPhone'],
  [/iPad/, 'iPad'],
  [/Android.*Mobile/, 'Celular Android'],
  [/Android/, 'Tableta Android'],
  [/Windows/, 'Computador Windows'],
  [/Macintosh/, 'Computador Mac'],
  [/CrOS/, 'Chromebook'],
  [/Linux/, 'Computador Linux'],
]
const NAVEGADORES = [
  [/Edg/, 'Edge'],
  [/OPR\//, 'Opera'],
  [/SamsungBrowser/, 'Internet de Samsung'],
  [/Firefox|FxiOS/, 'Firefox'],
  [/Chrome|CriOS/, 'Chrome'],
  [/Safari/, 'Safari'],
]

export function nombreDispositivo(texto) {
  const de = (lista) => lista.find(([patron]) => patron.test(texto || ''))?.[1]
  return [de(EQUIPOS), de(NAVEGADORES)].filter(Boolean).join(', ') || texto || ''
}
