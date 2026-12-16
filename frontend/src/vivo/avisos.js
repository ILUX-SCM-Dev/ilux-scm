// Cliente del canal en vivo /ws/avisos/ (#66, D22). El canal solo avisa {tipo, id}: la pantalla pide el detalle a
// la API. Si se cae, se reconecta solo con esperas crecientes; al reconectar, quien lo usa vuelve a pedir lo que
// pudo perderse (notificaciones guardadas y copia local).
//
// Latido (AUD-09, auditoría 2): cada 25 s se manda ping. Si en 10 s no llega NADA (pong ni aviso), la conexión se
// da por muerta aunque el navegador la vea abierta (pasa tras suspender el celular o cambiar de red) y se reconecta.
// Al volver a la pestaña o al recuperar la red se comprueba en el acto, sin esperar el siguiente ping.
export const ESPERAS_RECONEXION_SEG = [1, 2, 5, 10, 30]
export const PING_SEG = 25
export const ESPERA_PONG_SEG = 10
// Cierres del servidor que no se arreglan reintentando: sin sesión, o sesión cerrada / usuario desactivado
export const CIERRES_FINALES = [4401, 4403]
const ABIERTO = 1
const CONECTANDO = 0

export function urlAvisos(loc = window.location) {
  return `${loc.protocol === 'https:' ? 'wss' : 'ws'}://${loc.host}/ws/avisos/`
}

/**
 * Abre el canal. alAviso({tipo, id}); alConectar() en cada conexión (también las reconexiones); alCaer() cuando se
 * pierde; alFin(codigo) si el servidor la cerró para siempre. antesDeReconectar(): promesa que dice si vale la pena
 * reconectar (un rechazo en el saludo, sin sesión, el navegador lo ve como un cierre sin código).
 * Devuelve cerrar().
 */
export function conectarAvisos({
  alAviso,
  alConectar,
  alCaer,
  alFin,
  antesDeReconectar = async () => true,
  url = urlAvisos(),
  Socket = WebSocket,
  azar = Math.random,
  doc = typeof document === 'undefined' ? null : document,
  win = typeof window === 'undefined' ? null : window,
}) {
  let ws = null
  let intento = 0
  let reconexion = null // temporizador de la próxima reconexión
  let ping = null
  let esperaPong = null
  let cerrado = false

  const limpiarLatido = () => {
    clearInterval(ping)
    clearTimeout(esperaPong)
    ping = null
    esperaPong = null
  }

  // Suelta un socket sin que sus eventos vuelvan a llegar (no quedan conexiones duplicadas)
  function soltar(s) {
    if (!s) return
    s.onopen = s.onmessage = s.onclose = s.onerror = null
    try {
      s.close()
    } catch {
      /* ya estaba cerrado */
    }
  }

  function latir() {
    if (ws?.readyState !== ABIERTO) return
    try {
      ws.send(JSON.stringify({ tipo: 'ping' }))
    } catch {
      return caida(4000)
    }
    if (!esperaPong) esperaPong = setTimeout(() => caida(4000), ESPERA_PONG_SEG * 1000)
  }

  function abrir() {
    if (cerrado) return
    clearTimeout(reconexion)
    reconexion = null
    soltar(ws)
    limpiarLatido()
    const s = new Socket(url)
    ws = s
    s.onopen = () => {
      if (ws !== s) return
      intento = 0
      ping = setInterval(latir, PING_SEG * 1000)
      alConectar?.()
    }
    s.onmessage = (e) => {
      if (ws !== s) return
      clearTimeout(esperaPong) // llegó algo: la conexión vive
      esperaPong = null
      let m
      try {
        m = JSON.parse(e.data)
      } catch {
        return
      }
      if (m?.tipo && m.tipo !== 'pong') alAviso?.(m)
    }
    s.onclose = (e) => {
      if (ws !== s) return
      manejarCierre(e.code)
    }
  }

  // La conexión parecía abierta pero no responde: se suelta y se trata como una caída cualquiera
  function caida(codigo) {
    const s = ws
    ws = null
    soltar(s)
    manejarCierre(codigo)
  }

  function manejarCierre(codigo) {
    limpiarLatido()
    ws = null
    alCaer?.()
    if (cerrado) return
    if (CIERRES_FINALES.includes(codigo)) {
      terminar()
      alFin?.(codigo)
      return
    }
    programar()
  }

  function programar(ahora = false) {
    if (cerrado || reconexion) return
    const espera = ahora ? 0 : ESPERAS_RECONEXION_SEG[Math.min(intento, ESPERAS_RECONEXION_SEG.length - 1)]
    intento += 1
    // Un poco de azar (hasta +30 %) para que no reconecten todos los celulares a la vez tras una caída
    reconexion = setTimeout(reintentar, espera * 1000 * (1 + 0.3 * azar()))
  }

  async function reintentar() {
    reconexion = null
    if (cerrado) return
    let seguir
    try {
      seguir = await antesDeReconectar()
    } catch {
      seguir = true // sin señal: se sigue intentando
    }
    if (cerrado) return
    if (seguir) abrir()
    else {
      terminar()
      alFin?.(0)
    }
  }

  // Al volver a la pestaña o a la red: si no hay conexión, se reconecta ya; si la hay, se comprueba con un ping
  function comprobar() {
    if (cerrado || (doc && doc.visibilityState === 'hidden')) return
    if (ws?.readyState === ABIERTO) return latir()
    if (ws?.readyState === CONECTANDO) return
    clearTimeout(reconexion)
    reconexion = null
    intento = 0
    programar(true)
  }

  function terminar() {
    cerrado = true
    clearTimeout(reconexion)
    limpiarLatido()
    doc?.removeEventListener('visibilitychange', comprobar)
    win?.removeEventListener('online', comprobar)
  }

  doc?.addEventListener('visibilitychange', comprobar)
  win?.addEventListener('online', comprobar)
  abrir()
  return () => {
    terminar()
    const s = ws
    ws = null
    soltar(s)
  }
}
