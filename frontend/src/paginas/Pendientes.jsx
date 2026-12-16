import { useApp } from '../contexto.jsx'
import { fmtFecha } from '../util.js'
import Icono from '../componentes/Icono.jsx'

// Lo hecho sin señal que todavía no llega al servidor (#25). Se envía solo, en orden, al volver la conexión.
export default function Pendientes() {
  const { cola, colaAjena, enviarCola, descartarCola, online, avisar } = useApp()
  const hayPendientes = cola.some((c) => c.estado === 'pendiente')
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
          <span>Todo lo que hiciste ya está en el servidor.</span>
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
                    ? 'Rechazada por el servidor'
                    : c.intentos
                      ? `Pendiente · ${c.intentos} intento(s)`
                      : 'Pendiente'}
                </small>
                {c.error && (
                  <p className={c.estado === 'rechazada' ? 'msg-error' : 'ayuda'}>
                    <Icono n="alerta" size={16} />
                    {c.estado === 'rechazada' ? `Motivo: ${c.error}` : `Último intento: ${c.error}`}
                  </p>
                )}
              </div>
              <button
                className="btn btn-sec txt-bad"
                onClick={() =>
                  window.confirm(
                    c.estado === 'rechazada'
                      ? '¿Quitar esta acción rechazada de la lista?'
                      : '¿Descartar esta acción? No se enviará y no se podrá recuperar.',
                  ) && descartarCola(c.id)
                }
              >
                {c.estado === 'rechazada' ? 'Quitar' : 'Descartar'}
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
