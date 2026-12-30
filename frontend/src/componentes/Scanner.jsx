import { useEffect, useRef, useState } from 'react'
import { Html5Qrcode, Html5QrcodeSupportedFormats as F } from 'html5-qrcode'
import { pitido } from '../util.js'
import { fallaDe, MENSAJES, pasosPermiso } from './fallasCamara.js'
import Icono from './Icono.jsx'

// Lector por cámara. Requiere HTTPS o localhost (regla del navegador).
export default function Scanner({ onCodigo, onCerrar }) {
  const [falla, setFalla] = useState('') // una de MENSAJES
  const [intento, setIntento] = useState(0)
  const ultimo = useRef({ codigo: '', t: 0 })
  const cb = useRef(onCodigo)
  cb.current = onCodigo

  useEffect(() => {
    if (!window.isSecureContext) {
      console.warn(
        'Cámara: el navegador solo la deja usar con HTTPS o en localhost (en desarrollo, npm run dev:https).',
      )
      setFalla('https')
      return
    }
    const lector = new Html5Qrcode('lector-camara', {
      formatsToSupport: [
        F.CODE_128,
        F.CODE_39,
        F.CODE_93,
        F.EAN_13,
        F.EAN_8,
        F.UPC_A,
        F.UPC_E,
        F.ITF,
        F.CODABAR,
        F.QR_CODE,
      ],
      useBarCodeDetectorIfSupported: true,
      verbose: false,
    })
    let vivo = true
    lector
      .start(
        { facingMode: 'environment' },
        {
          fps: 12,
          // Resolución alta: los códigos de barras finos la necesitan
          videoConstraints: { facingMode: 'environment', width: { ideal: 1280 }, height: { ideal: 720 } },
          qrbox: (w, h) => ({ width: Math.max(160, w - 24), height: Math.max(90, Math.min(Math.round(h * 0.5), 180)) }),
        },
        (texto) => {
          const ahora = Date.now()
          if (texto === ultimo.current.codigo && ahora - ultimo.current.t < 2500) return
          ultimo.current = { codigo: texto, t: ahora }
          pitido()
          cb.current(texto)
        },
        () => {},
      )
      .catch((e) => {
        if (!vivo) return
        console.warn('Cámara:', e) // el detalle técnico es solo para quien da soporte (AUD-140)
        setFalla(fallaDe(e))
      })
    return () => {
      vivo = false
      lector.isScanning
        ? lector
            .stop()
            .then(() => lector.clear())
            .catch(() => {})
        : (() => {
            try {
              lector.clear()
            } catch {
              /* nada */
            }
          })()
    }
  }, [intento])

  if (falla) {
    const [titulo, texto] = MENSAJES[falla]
    return (
      <div className="scanner">
        <div className="stack-sm" role="alert">
          <p className="msg-error">
            <Icono n="alerta" size={20} />
            <strong>{titulo}</strong>
          </p>
          <p>{texto}</p>
          {falla === 'permiso' &&
            pasosPermiso().map(([cual, pasos, nota]) => (
              <div key={cual}>
                <strong>{cual}</strong>
                <ol>
                  {pasos.map((p) => (
                    <li key={p}>{p}</li>
                  ))}
                </ol>
                {nota && <p>{nota}</p>}
              </div>
            ))}
        </div>
        <button
          type="button"
          className="btn btn-pri"
          onClick={() => {
            setFalla('')
            setIntento((n) => n + 1)
          }}
        >
          Intentar otra vez
        </button>
        <button type="button" className="btn btn-sec" onClick={onCerrar}>
          Seguir sin la cámara
        </button>
      </div>
    )
  }
  return (
    <div className="scanner">
      <div id="lector-camara" />
      <button type="button" className="btn btn-sec" onClick={onCerrar}>
        Cerrar cámara
      </button>
    </div>
  )
}
