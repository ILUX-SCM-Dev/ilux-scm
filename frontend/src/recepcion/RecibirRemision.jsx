import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, clasificar } from '../api.js'
import Campo from '../componentes/campos/Campo.jsx'
import Icono from '../componentes/Icono.jsx'
import { usePadFirma } from '../componentes/usePadFirma.js'
import { useApp } from '../contexto.jsx'
import { BotonSoporte } from '../despacho/AccionesRemision.jsx'
import { formatearDecimal, plural } from '../formato.js'
import { cantidadConUnidad, conNombreRepetido, unidadEnTexto } from '../nombres.js'
import { abrirAMedias } from '../sinconexion/aMedias.js'
import { leerDato } from '../sinconexion/almacen.js'
import { nuevaAccion } from '../sinconexion/cola.js'
import { fmtFecha, uuid } from '../util.js'
import { useAviso } from '../vivo/useAviso.js'
import { idDeToken } from './qr.js'
import ResultadoRecepcion from './ResultadoRecepcion.jsx'
import { hayAlgo, pasarALaNueva, retomar } from './remisionCambiada.js'

// Cuánto se espera, antes de enviar, a saber si almacén cambió la remisión. Con señal débil no se hace esperar más
const ESPERA_REVISION_MS = 5000

// Recibir en la obra (#48, #49, #50; D16, D11, P2, P7). Quien escanea con su sesión confirma cada elemento
// (recibido o con novedad, con la cantidad que llegó) y firma. Con señal va directo; sin señal queda en Pendientes
// con su UUID y se envía al volver (la primera firma que llega al servidor gana).
export default function RecibirRemision({ token }) {
  const { maestros, online, user, avisar, ejecutarAccion } = useApp()
  const [rem, setRem] = useState(null)
  const [desdeCelular, setDesdeCelular] = useState(false)
  const [error, setError] = useState('')
  const [hecho, setHecho] = useState(null) // { enviada, accion }: ver ResultadoRecepcion

  const enviando = useRef(false) // lo pone el formulario mientras envía
  // AUD-129: lo marcado y lo escrito queda en el celular hasta firmar. La firma no se guarda
  const aMedias = useRef(null)
  const consultar = () => api.get(`/recepciones/remision/${encodeURIComponent(token)}/`)

  useEffect(() => {
    let vivo = true
    // Sin señal: la del paquete o la que se estaba recibiendo, la más nueva. Al recargar, el paquete se lee del celular
    const local = async () => {
      const id = idDeToken(token)
      const paquete = maestros.remisiones?.length ? maestros : await leerDato('paquete').catch(() => null)
      const r = (paquete?.remisiones || []).find((x) => x.id === id)
      const mia = aMedias.current.valor?.rem
      return mia && !(r?.version >= mia.version) ? mia : r
    }
    ;(async () => {
      aMedias.current ??= await abrirAMedias(user.id, `recibir_${idDeToken(token)}`)
      if (!vivo) return
      if (online) {
        try {
          const r = await consultar()
          if (vivo) {
            setRem(r)
            setDesdeCelular(false)
            setError('')
          }
          return
        } catch (e) {
          if (!['sin_conexion', 'tiempo', 'servidor'].includes(clasificar(e))) {
            if (vivo) setError(e.message)
            return
          }
        }
      }
      const r = await local()
      if (!vivo) return
      // AUD-119: si se va la señal con la remisión abierta, sigue la misma: quien recibe no pierde lo que escribió
      if (rem && !(r?.version > rem.version)) setDesdeCelular(Boolean(r))
      else if (r) {
        setRem(r)
        setDesdeCelular(true)
      } else
        setError('Sin señal y esta remisión no está guardada en el celular. Vuelve a intentarlo cuando tengas señal.')
    })()
    return () => {
      vivo = false
    }
  }, [token, online]) // eslint-disable-line react-hooks/exhaustive-deps

  // AUD-125: con señal, almacén también puede cambiarla mientras se recibe. Mientras se envía no se toca la pantalla:
  // el aviso puede ser el de esta misma recepción
  useAviso(['remision.cambio'], async ({ id }) => {
    if (!rem || hecho || (id && id !== rem.id)) return
    const r = await consultar().catch(() => null) // sin respuesta: se vuelve a revisar antes de enviar
    if (!r || enviando.current) return
    // Una respuesta que llega tarde no tapa la recepción que ya quedó hecha
    setRem((a) => (r.id === a.id && r.version >= a.version && !a.recepcion ? r : a))
    setDesdeCelular(false)
  })

  // Ya no se puede recibir (la recibió otra persona, la anularon): lo que quedó en el celular no sirve
  const cerrada = Boolean(rem?.recepcion || rem?.no_recibible)
  useEffect(() => {
    if (cerrada) aMedias.current.borrar()
  }, [cerrada])

  // Lo último que dice el servidor, si ya no se puede recibir lo que se firmó. null: se envía (sin señal o si no
  // responde, también: el servidor acepta la firma de la versión anterior, D7)
  async function loQueCambio(version) {
    if (!online) return null
    const espera = new Promise((ok) => setTimeout(ok, ESPERA_REVISION_MS, null))
    const r = await Promise.race([consultar().catch(() => null), espera])
    return r && (r.version !== version || r.recepcion || r.no_recibible) ? r : null
  }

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
      <ResultadoRecepcion
        rem={rem}
        token={token}
        hecho={hecho}
        alConfirmar={(r) => {
          setRem(r)
          setHecho({ enviada: true })
        }}
      />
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
          recibida={rem}
          aMedias={aMedias.current}
          ocupado={enviando}
          onListo={async (cuerpo) => {
            const otra = await loQueCambio(cuerpo.version)
            if (otra) return setRem(otra) // la pantalla dice qué cambió y pide firmar de nuevo
            const accion = nuevaAccion({
              tipo: 'recepcion.crear',
              entidad: `remision:${rem.id}`,
              ruta: '/recepciones/',
              datos: cuerpo,
              resumen: `Remisión ${rem.numero_texto} · recibir y firmar`,
              usuarioId: user.id,
            })
            const r = await ejecutarAccion(accion)
            await aMedias.current.borrar()
            if (r.datos) setRem(r.datos)
            setHecho({ enviada: Boolean(r.datos), accion: accion.id })
            avisar(r.datos ? `Remisión ${rem.numero_texto} recibida` : 'Firmada sin señal: quedó en Pendientes', 'ok')
          }}
        />
      )}
    </div>
  )
}

function Formulario({ recibida, aMedias, ocupado, onListo }) {
  // La remisión a la vista. Si llega otra versión cambia junto con las respuestas, que van por material (AUD-119)
  const [rem, setRem] = useState(recibida)
  const [inicio] = useState(() => retomar(aMedias.valor, recibida))
  const [filas, setFilas] = useState(inicio.filas)
  const [cambio, setCambio] = useState(inicio.cambio) // qué cambió almacén mientras se recibía
  useEffect(() => {
    if (hayAlgo(filas)) aMedias.guardar({ rem, filas, cambio })
  }, [rem, filas, cambio, aMedias])
  const { canvas, vacia, estaVacia, limpiar, imagen } = usePadFirma()
  const [error, setError] = useState('')
  const [errores, setErrores] = useState({})
  const [enviando, setEnviando] = useState(false)
  const lista = useRef(null)
  const [intento, setIntento] = useState(0)
  // Se lleva a la persona al primero que falta: en el celular queda fuera de la vista. Va apenas salen los errores, sin
  // esperar: si el cursor saltara un instante después, se perdería lo que ya empezó a escribir
  useEffect(() => {
    if (!intento) return
    const primero = lista.current?.querySelector('[data-falta]')
    primero?.scrollIntoView?.({ block: 'start' })
    primero?.querySelector('[aria-invalid], input')?.focus({ preventScroll: true })
  }, [intento])
  useEffect(() => {
    if (recibida.version === rem.version) return
    const { filas: nuevas, ...resto } = pasarALaNueva(rem, recibida, filas)
    const habiaFirma = !estaVacia()
    setRem(recibida)
    setFilas(nuevas)
    setErrores({})
    setError('')
    setCambio({ ...resto, habiaFirma })
    limpiar() // la firma vale por lo que se vio al firmar
  }, [recibida]) // eslint-disable-line react-hooks/exhaustive-deps
  // AUD-112: quien recibe no conoce los códigos. Solo sale si hay dos elementos con el mismo nombre
  const repetido = conNombreRepetido(rem.elementos)
  const cambiar = (id, parcial) => {
    setFilas((f) => ({ ...f, [id]: { ...f[id], ...parcial } }))
    // Se quita el error de lo que se acaba de corregir; los demás siguen a la vista
    setErrores((e) => ({ ...e, [id]: { ...e[id], ...Object.fromEntries(Object.keys(parcial).map((k) => [k, ''])) } }))
  }
  // AUD-128: solo marca lo que falta por marcar. Una novedad ya puesta se queda como la escribió la persona
  const hayNovedad = rem.elementos.some((e) => filas[e.material].resultado === 'NOVEDAD')
  const todosRecibidos = () => {
    const faltan = rem.elementos.filter((e) => !filas[e.material].resultado).map((e) => e.material)
    setFilas((f) => ({
      ...f,
      ...Object.fromEntries(faltan.map((m) => [m, { ...f[m], resultado: 'RECIBIDO' }])),
    }))
    setErrores((x) => Object.fromEntries(Object.entries(x).filter(([m]) => !faltan.includes(Number(m)))))
    setError('')
  }

  function revisar() {
    const errs = {}
    for (const e of rem.elementos) {
      const f = filas[e.material]
      const x = {}
      if (!f.resultado) x.resultado = 'Toca «Recibido» o «Con novedad».'
      else if (f.resultado === 'NOVEDAD') {
        const n = Number(String(f.recibido).replace(',', '.'))
        if (f.recibido.trim() === '' || Number.isNaN(n) || n < 0)
          x.recibido = 'Escribe con números cuánto llegó. Si no llegó nada, escribe 0.'
        else if (!e.admite_decimales && !Number.isInteger(n))
          x.recibido = `Escribe un número entero, sin decimales: se cuenta en ${unidadEnTexto(e.unidad, 2)}.`
        if (!f.novedad.trim()) x.novedad = 'Escribe qué pasó. Por ejemplo: «Llegó roto».'
      }
      if (Object.keys(x).length) errs[e.material] = x
    }
    setErrores(errs)
    return Object.keys(errs).length
  }

  async function firmar() {
    setError('')
    const faltan = revisar()
    if (faltan) {
      setError(
        `Falta completar ${plural(faltan, 'elemento', 'elementos')}. Arriba, en rojo, dice qué falta en cada uno.`,
      )
      return setIntento((n) => n + 1)
    }
    if (estaVacia()) return setError('Falta tu firma: dibújala con el dedo en el recuadro.')
    setEnviando(true)
    ocupado.current = true
    try {
      await onListo({
        id: uuid(),
        remision: rem.id,
        version: rem.version,
        firmada_en: new Date().toISOString(),
        firma: imagen(),
        elementos: rem.elementos.map((e) => {
          const f = filas[e.material]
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
    } finally {
      setEnviando(false)
      ocupado.current = false
    }
  }

  return (
    <>
      {cambio && <AvisoCambio cambio={cambio} />}
      {inicio.retomada && !cambio && (
        <p className="msg-aviso" role="status">
          <Icono n="check" size={18} />
          Seguimos donde ibas. Falta firmar.
        </p>
      )}
      <section className="stack" aria-labelledby="elementos-titulo">
        <div className="card stack-sm">
          <h2 id="elementos-titulo">¿Cómo llegó cada elemento?</h2>
          <p>
            Toca «Recibido» si llegó completo y en buen estado. Toca «Con novedad» si faltó, sobró o llegó dañado: ahí
            escribes qué pasó.
          </p>
          <button type="button" className="btn btn-sec" onClick={todosRecibidos}>
            <Icono n="check" size={20} /> {hayNovedad ? 'Lo demás llegó bien' : 'Todo llegó bien'}
          </button>
        </div>
        <ul className="lista-recepcion" ref={lista}>
          {rem.elementos.map((e) => {
            const f = filas[e.material]
            const x = errores[e.material] || {}
            const falta = x.resultado || x.recibido || x.novedad
            const nombre = repetido(e) ? `${e.nombre}, código ${e.codigo}` : e.nombre
            return (
              <li
                key={e.material}
                className={`card stack-sm${falta ? ' con-falta' : ''}`}
                data-falta={falta ? '' : undefined}
              >
                <div>
                  <h3>{e.nombre}</h3>
                  {repetido(e) && <p className="muted">Código {e.codigo}</p>}
                  <p>Enviado: {cantidadConUnidad(e.cantidad, e.unidad)}</p>
                  {cambio?.cambios[e.material] && (
                    <p className="msg-aviso">
                      <Icono n="alerta" size={18} />
                      {cambio.cambios[e.material]}
                    </p>
                  )}
                  {e.observacion && <p className="muted">Nota de almacén: {e.observacion}</p>}
                </div>
                <fieldset aria-describedby={x.resultado ? `falta-${e.id}` : undefined}>
                  <legend className="oculto-visual">¿Cómo llegó {nombre}?</legend>
                  <Opcion e={e} f={f} valor="RECIBIDO" texto="Recibido" cambiar={cambiar} />
                  <Opcion e={e} f={f} valor="NOVEDAD" texto="Con novedad" cambiar={cambiar} />
                </fieldset>
                {x.resultado && (
                  <p className="msg-error" id={`falta-${e.id}`} role="alert">
                    <Icono n="alerta" size={18} />
                    {x.resultado}
                  </p>
                )}
                {f.resultado === 'NOVEDAD' && (
                  <>
                    <Campo
                      etiqueta={
                        <>
                          ¿Cuánto llegó?<span className="oculto-visual"> {nombre}</span>
                        </>
                      }
                      requerido
                      error={x.recibido}
                    >
                      {(a) => (
                        <div className="con-unidad">
                          <input
                            {...a}
                            aria-describedby={[`unidad-${e.id}`, a['aria-describedby']].filter(Boolean).join(' ')}
                            inputMode="decimal"
                            autoComplete="off"
                            value={f.recibido}
                            onChange={(ev) => cambiar(e.material, { recibido: ev.target.value })}
                          />
                          <span id={`unidad-${e.id}`}>
                            <strong>{unidadEnTexto(e.unidad, 2)}</strong> de {formatearDecimal(Number(e.cantidad))}{' '}
                            {Number(e.cantidad) === 1 ? 'que se envió' : 'que se enviaron'}
                          </span>
                        </div>
                      )}
                    </Campo>
                    <Campo
                      etiqueta={
                        <>
                          ¿Qué pasó?<span className="oculto-visual"> {nombre}</span>
                        </>
                      }
                      requerido
                      error={x.novedad}
                      ayuda="Por ejemplo: faltaron 2, llegó roto, no es lo que se pidió."
                    >
                      {(a) => (
                        <textarea
                          {...a}
                          rows={3}
                          maxLength={1000}
                          value={f.novedad}
                          onChange={(ev) => cambiar(e.material, { novedad: ev.target.value })}
                        />
                      )}
                    </Campo>
                  </>
                )}
              </li>
            )
          })}
        </ul>
      </section>
      <section className="card stack-sm" aria-labelledby="firma-titulo">
        <h2 id="firma-titulo">Firma de quien recibe</h2>
        <p className="ayuda">Firmas con tu usuario: queda a tu nombre, con la fecha y la hora.</p>
        {cambio && (
          <p className="msg-aviso" role="alert">
            <Icono n="alerta" size={18} />
            Almacén cambió esta remisión. Revisa arriba qué cambió y firma{cambio.habiaFirma && ' de nuevo'}.
          </p>
        )}
        <div className="firma-caja">
          <canvas
            ref={canvas}
            className="firma-canvas"
            data-testid="firma-canvas"
            aria-label="Recuadro de firma. Dibuja con el dedo o el mouse."
          />
          {vacia && <span className="firma-hint">Firma aquí</span>}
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

// AUD-119: el detalle, arriba del formulario. Junto a la firma hay otro mensaje, por si la persona ya iba allá
function AvisoCambio({ cambio }) {
  const n = Object.keys(cambio.cambios).length
  return (
    <section className="card stack-sm aviso-clave" aria-labelledby="cambio-titulo">
      <h2 id="cambio-titulo">
        <Icono n="alerta" size={20} /> Almacén cambió esta remisión
      </h2>
      <p>
        Lo que ya marcaste y escribiste sigue aquí.{' '}
        {n > 0
          ? `Revisa ${n === 1 ? 'el elemento que cambió: lo dice' : `los ${n} elementos que cambiaron: lo dice`} debajo del nombre.`
          : cambio.quitados.length === 0 && 'Los elementos y las cantidades son los mismos.'}
        {cambio.habiaFirma && ' Tu firma se borró porque la remisión es otra: vuelve a firmar.'}
      </p>
      {cambio.quitados.length > 0 && (
        <>
          <p>Ya no vienen en la remisión:</p>
          <ul>
            {cambio.quitados.map((q) => (
              <li key={q.material}>
                {q.nombre}
                {q.escrito && `. Habías escrito: «${q.escrito}»`}
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  )
}

// Botón grande de una opción: se toca con el dedo, de pie y con guantes. Es un radio de verdad (teclado y lector)
function Opcion({ e, f, valor, texto, cambiar }) {
  return (
    <label className="opcion-recepcion">
      <input
        type="radio"
        name={`r-${e.id}`}
        checked={f.resultado === valor}
        onChange={() => cambiar(e.material, { resultado: valor })}
      />
      {texto}
    </label>
  )
}
