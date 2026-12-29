import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, clasificar } from '../api.js'
import Campo from '../componentes/campos/Campo.jsx'
import Icono from '../componentes/Icono.jsx'
import { usePadFirma } from '../componentes/usePadFirma.js'
import { useApp } from '../contexto.jsx'
import { BotonSoporte } from '../despacho/AccionesRemision.jsx'
import { formatearDecimal } from '../formato.js'
import { nuevaAccion } from '../sinconexion/cola.js'
import { etiquetaUnidad, fmtFecha, uuid } from '../util.js'
import { idDeToken } from './qr.js'

// Recibir en la obra (#48, #49, #50; D16, D11, P2, P7). Quien escanea con su sesión confirma cada elemento
// (recibido o con novedad, con la cantidad que llegó) y firma. Con señal va directo; sin señal queda en Pendientes
// con su UUID y se envía al volver (la primera firma que llega al servidor gana).
export default function RecibirRemision({ token }) {
  const { maestros, online, user, avisar, ejecutarAccion } = useApp()
  const [rem, setRem] = useState(null)
  const [desdeCelular, setDesdeCelular] = useState(false)
  const [error, setError] = useState('')
  const [hecho, setHecho] = useState(null) // 'enviada' | 'cola'

  useEffect(() => {
    let vivo = true
    const local = () => (maestros.remisiones || []).find((r) => r.id === idDeToken(token))
    ;(async () => {
      if (online) {
        try {
          const r = await api.get(`/recepciones/remision/${encodeURIComponent(token)}/`)
          if (vivo) setRem(r)
          return
        } catch (e) {
          if (!['sin_conexion', 'tiempo', 'servidor'].includes(clasificar(e))) {
            if (vivo) setError(e.message)
            return
          }
        }
      }
      const r = local()
      if (!vivo) return
      if (r) {
        setRem(r)
        setDesdeCelular(true)
      } else
        setError('Sin señal y esta remisión no está guardada en el celular. Vuelve a intentarlo cuando tengas señal.')
    })()
    return () => {
      vivo = false
    }
  }, [token, online]) // eslint-disable-line react-hooks/exhaustive-deps

  if (error)
    return (
      <div className="stack">
        <p className="msg-error" role="alert">
          <Icono n="alerta" size={18} />
          {error}
        </p>
        <Link to="/recibir">Escanear otra</Link>
      </div>
    )
  if (!rem) return <p className="muted">Abriendo la remisión…</p>
  if (hecho)
    return (
      <div className="stack" role="status">
        <h1>Remisión {rem.numero_texto}</h1>
        <p>
          <Icono n="check" size={18} />{' '}
          {hecho === 'enviada'
            ? 'Recibida y firmada.'
            : 'Firmada sin señal: quedó en Pendientes y se envía sola al volver la señal (si otra persona la firmó antes, te avisamos).'}
        </p>
        {rem.recepcion && <BotonSoporte rec={rem.recepcion} online={online} onError={(m) => avisar(m, 'error')} />}
        <Link to="/recibir">Escanear otra</Link>
      </div>
    )
  return (
    <div className="stack">
      <div className="cab-pagina">
        <h1>Recibir remisión N.º {rem.numero_texto}</h1>
        <p className="muted">
          {rem.proyecto_nombre}
          {rem.cliente_nombre ? ` · ${rem.cliente_nombre}` : ''} · solicitud{' '}
          <span className="sin-corte">{rem.solicitud_numero}</span>
          {rem.conductor ? ` · la trajo ${rem.conductor}` : ''}
        </p>
        {desdeCelular && <p className="ayuda">Sin señal: datos guardados en este celular.</p>}
      </div>
      {rem.recepcion ? (
        <>
          <p className="msg-error" role="alert">
            <Icono n="alerta" size={18} />
            Ya la recibió {rem.recepcion.receptor_nombre} el {fmtFecha(rem.recepcion.recibida_en)}
            {rem.recepcion.con_novedades ? ', con novedades' : ''}: no se puede firmar de nuevo.
          </p>
          {/* #51: quien la recibió puede bajar su soporte (la API revisa el permiso de todos modos) */}
          {rem.recepcion.receptor === user.id && !desdeCelular && (
            <BotonSoporte rec={rem.recepcion} online={online} onError={(m) => avisar(m, 'error')} />
          )}
        </>
      ) : rem.no_recibible ? ( // la regla y el texto son del servidor (AUD-109)
        <p className="msg-error" role="alert">
          <Icono n="alerta" size={18} />
          {rem.no_recibible}
        </p>
      ) : (
        <Formulario
          rem={rem}
          onListo={async (cuerpo) => {
            const accion = nuevaAccion({
              tipo: 'recepcion.crear',
              entidad: `remision:${rem.id}`,
              ruta: '/recepciones/',
              datos: cuerpo,
              resumen: `Remisión ${rem.numero_texto} · recibir y firmar`,
              usuarioId: user.id,
            })
            const r = await ejecutarAccion(accion)
            if (r.datos) setRem(r.datos)
            setHecho(r.datos ? 'enviada' : 'cola')
            avisar(r.datos ? `Remisión ${rem.numero_texto} recibida` : 'Firmada sin señal: quedó en Pendientes', 'ok')
          }}
        />
      )}
    </div>
  )
}

function Formulario({ rem, onListo }) {
  const [filas, setFilas] = useState(() =>
    Object.fromEntries(rem.elementos.map((e) => [e.id, { resultado: '', recibido: '', novedad: '' }])),
  )
  const { canvas, vacia, estaVacia, limpiar, imagen } = usePadFirma()
  const [error, setError] = useState('')
  const [errores, setErrores] = useState({})
  const [enviando, setEnviando] = useState(false)
  const cambiar = (id, parcial) => {
    setFilas((f) => ({ ...f, [id]: { ...f[id], ...parcial } }))
    setErrores((e) => ({ ...e, [id]: '' }))
  }
  const todosRecibidos = () =>
    setFilas(Object.fromEntries(rem.elementos.map((e) => [e.id, { ...filas[e.id], resultado: 'RECIBIDO' }])))

  function revisar() {
    const errs = {}
    for (const e of rem.elementos) {
      const f = filas[e.id]
      if (!f.resultado) errs[e.id] = 'Marca si llegó bien o con novedad.'
      else if (f.resultado === 'NOVEDAD') {
        const n = Number(String(f.recibido).replace(',', '.'))
        if (!f.novedad.trim()) errs[e.id] = 'Describe la novedad.'
        else if (f.recibido === '' || Number.isNaN(n) || n < 0) errs[e.id] = 'Escribe cuánto llegó (puede ser 0).'
        else if (!e.admite_decimales && !Number.isInteger(n)) errs[e.id] = `En ${e.unidad} la cantidad es entera.`
      }
    }
    setErrores(errs)
    return Object.keys(errs).length === 0
  }

  async function firmar() {
    setError('')
    if (!revisar()) return setError('Revisa los elementos marcados.')
    if (estaVacia()) return setError('Firma en el recuadro.')
    setEnviando(true)
    try {
      await onListo({
        id: uuid(),
        remision: rem.id,
        version: rem.version,
        firmada_en: new Date().toISOString(),
        firma: imagen(),
        elementos: rem.elementos.map((e) => {
          const f = filas[e.id]
          return f.resultado === 'RECIBIDO'
            ? { elemento: e.id, resultado: 'RECIBIDO' }
            : {
                elemento: e.id,
                resultado: 'NOVEDAD',
                recibido: String(Number(String(f.recibido).replace(',', '.'))),
                novedad: f.novedad.trim(),
              }
        }),
      })
    } catch (e) {
      setError(e.message)
      setEnviando(false)
    }
  }

  return (
    <>
      <section className="card stack" aria-labelledby="elementos-titulo">
        <div className="fila-entre">
          <h2 id="elementos-titulo">Confirma cada elemento</h2>
          <button type="button" className="btn btn-sec" onClick={todosRecibidos}>
            Todo llegó bien
          </button>
        </div>
        <ul className="lista-recepcion">
          {rem.elementos.map((e) => {
            const f = filas[e.id]
            return (
              <li key={e.id} className="stack-sm">
                <p>
                  <strong>
                    {e.codigo} · {e.nombre}
                  </strong>{' '}
                  — {formatearDecimal(Number(e.cantidad))} {etiquetaUnidad(e.unidad)}
                  {e.observacion && <small className="muted"> · {e.observacion}</small>}
                </p>
                <fieldset className="fila-izq">
                  <legend className="oculto-visual">Resultado de {e.codigo}</legend>
                  <label className="check">
                    <input
                      type="radio"
                      name={`r-${e.id}`}
                      checked={f.resultado === 'RECIBIDO'}
                      onChange={() => cambiar(e.id, { resultado: 'RECIBIDO' })}
                    />
                    Recibido
                  </label>
                  <label className="check">
                    <input
                      type="radio"
                      name={`r-${e.id}`}
                      checked={f.resultado === 'NOVEDAD'}
                      onChange={() => cambiar(e.id, { resultado: 'NOVEDAD' })}
                    />
                    Con novedad
                  </label>
                </fieldset>
                {f.resultado === 'NOVEDAD' && (
                  <div className="grid2">
                    <Campo etiqueta={`Cantidad que llegó de ${e.codigo}`} requerido>
                      {(a) => (
                        <input
                          {...a}
                          inputMode="decimal"
                          value={f.recibido}
                          onChange={(ev) => cambiar(e.id, { recibido: ev.target.value })}
                        />
                      )}
                    </Campo>
                    <Campo
                      etiqueta={`Novedad de ${e.codigo}`}
                      requerido
                      ayuda="Daño, cantidad distinta o faltante, incompleto, condiciones distintas…"
                    >
                      {(a) => (
                        <textarea
                          {...a}
                          rows={2}
                          maxLength={1000}
                          value={f.novedad}
                          onChange={(ev) => cambiar(e.id, { novedad: ev.target.value })}
                        />
                      )}
                    </Campo>
                  </div>
                )}
                {errores[e.id] && (
                  <p className="txt-bad" role="alert">
                    {errores[e.id]}
                  </p>
                )}
              </li>
            )
          })}
        </ul>
      </section>
      <section className="card stack-sm" aria-labelledby="firma-titulo">
        <h2 id="firma-titulo">Firma de quien recibe</h2>
        <p className="ayuda">Firmas con tu usuario: queda a tu nombre, con la fecha y la hora.</p>
        <div className="firma-caja">
          <canvas
            ref={canvas}
            className="firma-canvas"
            data-testid="firma-canvas"
            aria-label="Recuadro de firma. Dibuja con el dedo o el mouse."
          />
          {vacia && <span className="firma-hint">Firme aquí</span>}
        </div>
        {error && (
          <p className="msg-error" role="alert">
            <Icono n="alerta" size={18} />
            {error}
          </p>
        )}
        <div className="fila-botones">
          <button type="button" className="btn btn-sec" onClick={limpiar} disabled={enviando}>
            Limpiar firma
          </button>
          <button type="button" className="btn btn-pri" onClick={firmar} disabled={enviando}>
            {enviando ? 'Guardando…' : 'Firmar y recibir'}
          </button>
        </div>
      </section>
    </>
  )
}
