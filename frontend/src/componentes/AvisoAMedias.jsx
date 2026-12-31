import Icono from './Icono.jsx'

// AUD-129: al volver a algo que se dejó a medias. Los cambios ya están puestos; la persona decide si sigue o los borra
export default function AvisoAMedias({ onSeguir, onEmpezar }) {
  return (
    <section className="card stack-sm" role="status">
      <p className="msg-aviso">
        <Icono n="info" size={18} />
        <span>
          <strong>Seguimos donde ibas.</strong> Tus cambios están aquí, pero todavía no los has guardado.
        </span>
      </p>
      <div className="fila-botones">
        <button type="button" className="btn btn-sec" onClick={onEmpezar}>
          Empezar de nuevo
        </button>
        <button type="button" className="btn btn-pri" onClick={onSeguir}>
          Seguir con mis cambios
        </button>
      </div>
    </section>
  )
}
