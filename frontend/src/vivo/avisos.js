// Cliente del canal en vivo /ws/avisos/ (#66, D22). El canal solo avisa {tipo, id}: la pantalla pide el detalle a
// la API. Si se cae, se reconecta solo con esperas crecientes; al reconectar, quien lo usa vuelve a pedir lo que
// pudo perderse (notificaciones guardadas y copia local).
export const ESPERAS_RECONEXION_SEG = [1, 2, 5, 10, 30]
export const PING_SEG = 25
// Cierres del servidor que no se arreglan reintentando: sin sesión, o sesión cerrada / usuario desactivado
export const CIERRES_FINALES = [4401, 4403]

export function urlAvisos(loc = window.location) {
  return `${loc.protocol === 'https:' ? 'wss' : 'ws'}://${loc.host}/ws/avisos/`
}

/**
 * Abre el canal. alAviso({tipo, id}); alConectar() en cada conexión (también las reconexiones);
 * alFin(codigo) si el servidor la cerró para siempre. Devuelve cerrar().
 */
// antesDeReconectar(): promesa que dice si vale la pena reconectar. Un rechazo en el saludo (sin sesión) el
// navegador lo ve como un cierre cualquiera, sin código: por eso se pregunta a la API antes de reintentar.
export function conectarAvisos({
  alAviso,
  alConectar,
  alCaer,
  alFin,
  antesDeReconectar = async () => true,
  url = urlAvisos(),
  Socket = WebSocket,
  azar = Math.random,
}) {
  let ws = null
  let intento = 0
  let temporizador = null
  let ping = null
  let cerrado = false

  function abrir() {
    if (cerrado) return
    ws = new Socket(url)
    ws.onopen = () => {
      intento = 0
      clearInterval(ping)
      ping = setInterval(() => ws?.readyState === 1 && ws.send(JSON.stringify({ tipo: 'ping' })), PING_SEG * 1000)
      alConectar?.()
    }
    ws.onmessage = (e) => {
      let m
      try {
        m = JSON.parse(e.data)
      } catch {
        return
      }
      if (m?.tipo && m.tipo !== 'pong') alAviso?.(m)
    }
    ws.onclose = (e) => {
      clearInterval(ping)
      alCaer?.()
      if (cerrado) return
      if (CIERRES_FINALES.includes(e.code)) {
        cerrado = true
        alFin?.(e.code)
        return
      }
      const espera = ESPERAS_RECONEXION_SEG[Math.min(intento, ESPERAS_RECONEXION_SEG.length - 1)]
      intento += 1
      // Un poco de azar (hasta +30 %) para que no reconecten todos los celulares a la vez tras una caída
      temporizador = setTimeout(reintentar, espera * 1000 * (1 + 0.3 * azar()))
    }
  }

  async function reintentar() {
    if (cerrado) return
    let seguir
    try {
      seguir = await antesDeReconectar()
    } catch {
      seguir = true // sin señal: se sigue intentando
    }
    if (seguir) abrir()
    else {
      cerrado = true
      alFin?.(0)
    }
  }

  abrir()
  return () => {
    cerrado = true
    clearTimeout(temporizador)
    clearInterval(ping)
    ws?.close()
  }
}
