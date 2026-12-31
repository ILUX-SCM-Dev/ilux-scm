import { useNavigate } from 'react-router-dom'
import { useApp } from '../contexto.jsx'
import { CAIDAS, entidadDe, estaAtascada } from '../sinconexion/cola.js'
import { fmtFecha } from '../util.js'
import Icono from '../componentes/Icono.jsx'
import { plural } from '../formato.js'

// Lo hecho sin señal que todavía no llega al servidor (#25). Se envía solo, en orden, al volver la conexión.
// Qué se pierde al quitarla y qué queda por hacer (AUD-143). Solo las solicitudes se recuperan en el formulario.
function preguntaQuitar(c) {
  if (c.tipo === 'recepcion.crear')
    return '¿Quitar esta recepción de la lista? No se enviará y la remisión sigue sin recibir: tienes que volver a recibirla.'
  if (CAIDAS.includes(c.estado))
    return '¿Quitar esta acción de la lista? No se enviará. Para conservar lo escrito, usa «Recuperar en el formulario».'
  return '¿Descartar esta acción? No se enviará y no se podrá recuperar.'
}

export default function Pendientes() {
  const { cola, colaAjena, enviarCola, descartarCola, recuperarCadena, online, avisar } = useApp()
  const nav = useNavigate()
  const hayPendientes = cola.some((c) => c.estado === 'pendiente')
  // La primera acción caída de cada solicitud lleva el botón para recuperarla en el formulario (AUD-08)
  const primeraCaida = new Set()
  const vistas = new Set()
  for (const c of cola) {
    const e = entidadDe(c)
    if (CAIDAS.includes(c.estado) && e.startsWith('solicitud:') && !vistas.has(e)) {
      vistas.add(e)
      primeraCaida.add(c.id)
    }
  }
  async function recuperar(c) {
    try {
      const aviso = await recuperarCadena(entidadDe(c))
      if (!aviso) return
      avisar(aviso)
      nav('/solicitudes/nueva')
    } catch (e) {
      avisar(e.sinConexion ? 'Para recuperarla necesitas señal.' : e.message, 'error')
    }
  }
  return (
    <div className="stack">
      <div className="cab-pagina">
        <h1>Pendientes de enviar</h1>
        <p className="muted">Lo hecho sin señal. Se envía solo, en orden, al volver la conexión.</p>
      </div>
      {cola.length === 0 && (
        <div className="vacio">
          <Icono n="check" size={28} />
          <strong>No hay nada pendiente</strong>
          <span>Todo lo que hiciste ya está guardado en el sistema.</span>
        </div>
      )}
      {colaAjena > 0 && (
        <p className="ayuda">
          En este celular hay {colaAjena === 1 ? '1 acción de otra cuenta' : `${colaAjena} acciones de otra cuenta`}{' '}
          esperando a que esa persona vuelva a entrar. No se ven ni se envían desde tu sesión.
        </p>
      )}
      {cola.length > 0 && (
        <div className="lista">
          {cola.map((c) => (
            <article className="fila-herr" key={c.id}>
              <div className="fila-herr-info">
                <strong>
                  {c.resumen} · {fmtFecha(c.creada)}
                </strong>
                <small>
                  {c.estado === 'rechazada'
                    ? 'No se pudo guardar'
                    : c.estado === 'bloqueada'
                      ? 'Detenida: depende de otra que no se pudo guardar'
                      : estaAtascada(c)
                        ? `No se ha podido enviar · ${plural(c.intentos, 'intento', 'intentos')}`
                        : c.intentos
                          ? `Pendiente · ${plural(c.intentos, 'intento', 'intentos')}`
                          : 'Pendiente'}
                </small>
                {estaAtascada(c) && (
                  <p className="msg-error" role="status">
                    <Icono n="alerta" size={16} />
                    El sistema no ha podido guardar este envío. No se pierde: está en este celular y se sigue intentando
                    solo. Avísale al administrador y muéstrale esta pantalla. No lo descartes.
                  </p>
                )}
                {c.error && (
                  <p className={CAIDAS.includes(c.estado) ? 'msg-error' : 'ayuda'}>
                    <Icono n="alerta" size={16} />
                    {CAIDAS.includes(c.estado) ? `Motivo: ${c.error}` : `Último intento: ${c.error}`}
                  </p>
                )}
              </div>
              {primeraCaida.has(c.id) && (
                <button className="btn btn-pri" disabled={!online} onClick={() => recuperar(c)}>
                  Recuperar en el formulario
                </button>
              )}
              <button
                className="btn btn-sec txt-bad"
                onClick={() => window.confirm(preguntaQuitar(c)) && descartarCola(c.id)}
              >
                {CAIDAS.includes(c.estado) ? 'Quitar' : 'Descartar'}
              </button>
            </article>
          ))}
        </div>
      )}
      {hayPendientes && (
        <button
          className="btn btn-pri"
          disabled={!online}
          onClick={async () => {
            const n = await enviarCola(true)
            if (!n) avisar('No se pudo enviar todavía.', 'error')
          }}
        >
          Reintentar ahora
        </button>
      )}
    </div>
  )
}
