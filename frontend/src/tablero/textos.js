// Lo que dice el tablero de la directora (D32), sin jerga ni códigos internos

// Nombres cortos: el estado completo no cabe en una casilla
export const CORTO = {
  DEVUELTA: 'Devuelta',
  PENDIENTE_APROBACION_CLIENTE: 'Pendiente del cliente',
  AUTORIZADA: 'Autorizada',
  GENERADA: 'Generada, sin despachar',
  DESPACHADA: 'En camino',
}

export const CIFRAS_PERIODO = [
  [
    'Solicitudes',
    [
      ['enviadas', 'Enviadas'],
      ['remisionadas', 'Remisionadas'],
      ['canceladas', 'Canceladas'],
    ],
  ],
  [
    'Remisiones',
    [
      ['generadas', 'Generadas'],
      ['recibidas', 'Recibidas'],
      ['con_novedades', 'Con novedades'],
      ['anuladas', 'Anuladas'],
    ],
  ],
]

// La lista que abre una cifra, con su mismo filtro. En Solicitudes, sin estado son todas (no «Por atender»)
export function enlaceDe({ lista, filtro }) {
  const ruta = lista === 'solicitudes' ? '/panel-solicitudes' : '/remisiones'
  const p = new URLSearchParams(lista === 'solicitudes' ? { estado: 'todas', ...filtro } : filtro)
  return `${ruta}?${p}`
}

// 187200 → «2 días y 4 h». Con días no se dicen los minutos: es un tiempo típico, no una medida exacta
export function duracion(segundos) {
  const minutos = Math.round(segundos / 60)
  if (minutos < 1) return 'menos de 1 min'
  if (minutos < 60) return `${minutos} min`
  const horas = Math.round(minutos / 60)
  if (horas < 24) return `${horas} h`
  const [d, h] = [Math.floor(horas / 24), horas % 24]
  return `${d} ${d === 1 ? 'día' : 'días'}${h ? ` y ${h} h` : ''}`
}
