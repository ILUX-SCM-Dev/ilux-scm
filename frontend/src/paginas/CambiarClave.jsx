import { useEffect, useId, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { api } from '../api.js'
import { useApp } from '../contexto.jsx'
import Icono from '../componentes/Icono.jsx'
import PantallaAcceso from '../componentes/PantallaAcceso.jsx'
import CampoClave from '../componentes/campos/CampoClave.jsx'
import { requisitosClave } from '../requisitosClave.js'

// Cambiar la propia contraseña (#20, AUD-117). Obligatorio al entrar con una clave temporal: hasta cambiarla, la API
// solo deja usar /api/auth/, y la pantalla es como la del ingreso, sin menú.
export default function CambiarClave({ obligatorio = false }) {
  const { user, actualizarUsuario, salir, avisar, cargarMaestros } = useApp()
  const nav = useNavigate()
  const { key } = useLocation()
  const [datos, setDatos] = useState({ actual: '', nueva: '', repetir: '' })
  const [errores, setErrores] = useState({})
  const [ocupado, setOcupado] = useState(false)
  const caja = useRef(null)
  const idRequisitos = useId()
  const requisitos = requisitosClave(datos.nueva, datos.repetir)

  // Con un error, el cursor queda en el primer campo por corregir
  useEffect(() => {
    if (Object.keys(errores).length) caja.current?.querySelector('[aria-invalid="true"]')?.focus()
  }, [errores])

  const poner = (campo) => (valor) => {
    setDatos((d) => ({ ...d, [campo]: valor }))
    if (errores[campo] || errores.general) {
      const { [campo]: _, general: __, ...resto } = errores
      setErrores(resto)
    }
  }

  async function enviar(e) {
    e.preventDefault()
    if (ocupado) return
    const falta = (id) => requisitos.find((r) => r.id === id && !r.cumple)?.falta
    const faltan = {
      actual: datos.actual ? '' : obligatorio ? 'Escribe la clave temporal que te dieron.' : 'Escribe la que usas hoy.',
      nueva: falta('largo') || falta('letras'),
      repetir: falta('iguales'),
    }
    const conError = Object.fromEntries(Object.entries(faltan).filter(([, v]) => v))
    setErrores(conError)
    if (Object.keys(conError).length) return
    setOcupado(true)
    try {
      const r = await api.post('/auth/cambiar-clave/', { actual: datos.actual, nueva: datos.nueva })
      avisar('Listo, tu contraseña quedó guardada. Úsala la próxima vez que entres.')
      actualizarUsuario(r.user)
      cargarMaestros?.()
      nav('/', { replace: true })
    } catch (err) {
      const { actual, nueva } = err.errores || {}
      if (err.sinConexion) setErrores({ general: 'No hay conexión. Lo que escribiste sigue aquí: intenta de nuevo.' })
      else if (actual || nueva)
        setErrores({ ...(actual && { actual: actual.join(' ') }), ...(nueva && { nueva: nueva.join(' ') }) })
      else setErrores({ general: err.message })
      setOcupado(false)
    }
  }

  const campos = (
    <div className="stack" ref={caja}>
      <CampoClave
        etiqueta={obligatorio ? 'Clave temporal' : 'Contraseña de hoy'}
        ayuda={obligatorio ? 'La misma con la que acabas de entrar.' : undefined}
        autoComplete="current-password"
        value={datos.actual}
        onChange={poner('actual')}
        error={errores.actual}
      />
      {/* Antes del campo: con el teclado abierto en el celular, lo de abajo no se ve */}
      <div className="requisitos" id={idRequisitos}>
        <p>Tu contraseña nueva necesita:</p>
        <ul>
          {requisitos.map((r) => (
            <li key={r.id} className={r.cumple ? 'cumple' : ''}>
              <span className="requisito-marca" aria-hidden="true">
                {r.cumple && <Icono n="check" size={16} />}
              </span>
              <span>
                {r.texto}
                <strong>{r.cumple ? ' · Listo' : ' · Falta'}</strong>
              </span>
            </li>
          ))}
        </ul>
        <p className="muted">Puede llevar tu nombre, pero no ser solo tu nombre o tu usuario.</p>
      </div>
      <CampoClave
        etiqueta="Contraseña nueva"
        autoComplete="new-password"
        value={datos.nueva}
        onChange={poner('nueva')}
        error={errores.nueva}
        describe={idRequisitos}
      />
      <CampoClave
        etiqueta="Escríbela otra vez"
        autoComplete="new-password"
        value={datos.repetir}
        onChange={poner('repetir')}
        error={errores.repetir}
      />
      {errores.general && (
        <p className="msg-error" role="alert">
          <Icono n="alerta" size={20} />
          {errores.general}
        </p>
      )}
    </div>
  )
  const guardar = ocupado ? 'Guardando…' : 'Guardar contraseña'

  if (obligatorio)
    return (
      <PantallaAcceso
        onSubmit={enviar}
        titulo={
          <div className="cab-pagina">
            <h1>Hola, {user.nombre}</h1>
            <p>
              Entraste con una clave temporal. Crea una contraseña que solo tú conozcas: lo que firmes queda a tu
              nombre.
            </p>
          </div>
        }
      >
        {campos}
        <button className="btn btn-pri ancho" disabled={ocupado}>
          {ocupado ? guardar : 'Guardar y entrar'}
        </button>
        <button type="button" className="btn btn-sec ancho" onClick={salir}>
          Salir
        </button>
      </PantallaAcceso>
    )

  return (
    <div className="stack mi-clave">
      <button type="button" className="btn btn-sec" onClick={() => (key === 'default' ? nav('/') : nav(-1))}>
        <Icono n="atras" size={18} /> Volver
      </button>
      <form className="acceso-caja" onSubmit={enviar} noValidate>
        <div className="cab-pagina">
          <h1>Cambiar mi contraseña</h1>
          <p>No la compartas con nadie: lo que firmes queda a tu nombre.</p>
        </div>
        {campos}
        <button className="btn btn-pri ancho" disabled={ocupado}>
          {guardar}
        </button>
      </form>
    </div>
  )
}
