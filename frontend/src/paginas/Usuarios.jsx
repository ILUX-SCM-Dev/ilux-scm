import { useCallback, useEffect, useState } from 'react'
import { api } from '../api.js'
import ClaveTemporal from '../componentes/ClaveTemporal.jsx'
import Confirmar from '../componentes/Confirmar.jsx'
import { useApp } from '../contexto.jsx'
import FormEdicion from '../componentes/FormEdicion.jsx'
import Icono from '../componentes/Icono.jsx'
import { Campo } from '../componentes/campos/index.js'
import { fmtFecha } from '../util.js'
import Tabla from '../componentes/Tabla.jsx'
import { useEdicion } from '../componentes/useEdicion.js'

const COLUMNAS = [
  ['Nombre', 'nombre'],
  ['Usuario', 'corto'],
  ['Perfil', 'corto'],
  ['Cédula', 'corto'],
  ['Último ingreso', 'corto'],
  ['Acciones', 'acciones'],
]

// Panel de usuarios (#20): la líder y el administrador crean, editan, activan o desactivan y restablecen claves.
// La líder no gestiona Líder ni Administrador (eso lo hace el administrador). La API vuelve a revisarlo todo.
const PERFILES = [
  ['OPERATIVO', 'Operativo / Ingeniería'],
  ['ALMACEN', 'Almacén'],
  ['DIRECTOR', 'Director operativo'],
  ['LIDER', 'Líder de servicios'],
  ['ADMIN', 'Administrador'],
]
const RESERVADOS = ['LIDER', 'ADMIN']
const VACIO = { username: '', first_name: '', last_name: '', perfil: 'OPERATIVO', cedula: '' }
const AYUDA_CEDULA = 'Opcional. Solo la ve quien gestiona usuarios. Si no la necesitan, déjala vacía.'

function SelectorPerfil({ valor, onCambio, opciones, ...resto }) {
  return (
    <select {...resto} value={valor || ''} onChange={(e) => onCambio(e.target.value)}>
      {opciones.map(([v, t]) => (
        <option key={v} value={v}>
          {t}
        </option>
      ))}
    </select>
  )
}

export default function Usuarios() {
  const { user, avisar } = useApp()
  const esAdmin = user.perfil === 'ADMIN'
  const opciones = PERFILES.filter(([p]) => esAdmin || !RESERVADOS.includes(p))
  const [lista, setLista] = useState([])
  const [nuevo, setNuevo] = useState(VACIO)
  const [clave, setClave] = useState(null) // { id, nombre, username, clave }: se muestra una sola vez
  const [preguntar, setPreguntar] = useState(null) // lo que se va a confirmar (AUD-132)
  const [volverA, setVolverA] = useState(null) // { id }: la fila a la que vuelve el cursor
  const edicion = useEdicion() // AUD-123
  const [error, setError] = useState('')

  const cargar = useCallback(() => api.get('/usuarios/').then(setLista), [])
  useEffect(() => {
    cargar().catch((e) => setError(e.message))
  }, [cargar])

  // El error es de lo último que se intentó: se quita al corregir un campo o al hacer otra cosa bien (AUD-124)
  const escribir = (parcial) => {
    setNuevo({ ...nuevo, ...parcial })
    setError('')
  }

  // Después de anotar la clave, la persona queda en la fila de ese usuario (si es nuevo, ahí lo encuentra)
  const anotada = () => {
    setVolverA({ id: clave.id })
    setClave(null)
  }
  const { raiz } = edicion
  useEffect(() => {
    if (!volverA) return
    const editar = raiz.current?.querySelector(`[data-editar="usuario-${volverA.id}"]`)
    editar?.focus({ preventScroll: true })
    editar?.scrollIntoView?.({ block: 'center' })
  }, [volverA, raiz])

  const puedeTocar = (u) => esAdmin || !RESERVADOS.includes(u.perfil)

  async function crear(e) {
    e.preventDefault()
    setError('')
    try {
      const r = await api.post('/usuarios/', nuevo)
      setClave({ id: r.id, nombre: nombreDe(nuevo), username: r.username, clave: r.clave_temporal })
      setNuevo(VACIO)
      await cargar().catch((err) => avisar(err.message, 'error')) // ya se creó: esto es solo la lista
    } catch (err) {
      setError(err.message)
    }
  }

  async function accion(u, ruta, mensaje) {
    try {
      const r = await api.post(`/usuarios/${u.id}/${ruta}/`)
      if (r.clave_temporal) {
        setPreguntar(null) // la clave reemplaza la pregunta: nunca dos ventanas a la vez
        setClave({ id: u.id, nombre: nombreDe(u), username: u.username, clave: r.clave_temporal })
      }
      await cargar()
      setError('')
      avisar(mensaje)
    } catch (err) {
      avisar(err.message, 'error')
    }
  }

  const preguntarClave = (u) =>
    setPreguntar({
      titulo: `¿Darle una clave nueva a ${nombreDe(u)}?`,
      texto:
        'La clave que usa ahora deja de servir y su sesión se cierra en todos sus dispositivos. Te mostramos una clave temporal para que se la entregues.',
      boton: 'Restablecer clave',
      onConfirmar: () => accion(u, 'restablecer-clave', 'Clave restablecida.'),
    })
  const preguntarDesactivar = (u) =>
    setPreguntar({
      titulo: `¿Desactivar a ${nombreDe(u)}?`,
      texto:
        'Ya no podrá entrar y su sesión se cierra en todos sus dispositivos. Lo que hizo se conserva, y puedes activar su usuario otra vez cuando quieras.',
      boton: 'Desactivar',
      peligro: true,
      onConfirmar: () => accion(u, 'desactivar', 'Usuario desactivado: su sesión se cerró.'),
    })

  async function eliminar(u) {
    if (
      !window.confirm(`¿Eliminar a ${u.username}? Nunca entró ni hizo nada en la app, así que no se pierde historial.`)
    )
      return
    try {
      await api.del(`/usuarios/${u.id}/`)
      await cargar()
      setError('')
      avisar('Usuario eliminado.')
    } catch (err) {
      avisar(err.message, 'error')
    }
  }

  async function guardarEdicion({ id, datos }) {
    await api.patch(`/usuarios/${id}/`, datos)
    await cargar().catch((err) => avisar(err.message, 'error')) // ya se guardó: esto es solo la lista
    setError('')
    avisar('Usuario actualizado.')
  }

  const nombreDe = (u) => `${u.first_name} ${u.last_name}`.trim() || u.username
  const { abierta, cambiar } = edicion
  const editarUsuario = (fuera) => (
    <tr key="editar" className="fila-edicion">
      <td colSpan={COLUMNAS.length}>
        <FormEdicion
          edicion={edicion}
          titulo={`Editar usuario: ${abierta.nombre}`}
          fuera={fuera}
          onGuardar={guardarEdicion}
        >
          <Campo etiqueta="Nombre" requerido>
            {(a) => (
              <input
                {...a}
                value={abierta.datos.first_name}
                onChange={(e) => cambiar({ first_name: e.target.value })}
              />
            )}
          </Campo>
          <Campo etiqueta="Apellidos">
            {(a) => (
              <input {...a} value={abierta.datos.last_name} onChange={(e) => cambiar({ last_name: e.target.value })} />
            )}
          </Campo>
          <Campo etiqueta="Cédula" ayuda={AYUDA_CEDULA}>
            {(a) => (
              <input
                {...a}
                inputMode="numeric"
                autoComplete="off"
                value={abierta.datos.cedula || ''}
                onChange={(e) => cambiar({ cedula: e.target.value.replace(/[^0-9]/g, '') })}
              />
            )}
          </Campo>
          <Campo etiqueta="Perfil" ayuda="Al cambiarlo, su sesión se cierra para que entre con los permisos nuevos.">
            {(a) => (
              <SelectorPerfil
                {...a}
                valor={abierta.datos.perfil}
                opciones={opciones}
                onCambio={(v) => cambiar({ perfil: v })}
              />
            )}
          </Campo>
        </FormEdicion>
      </td>
    </tr>
  )

  return (
    <div className="stack letra-16" ref={edicion.raiz}>
      {preguntar && (
        <Confirmar {...preguntar} onCerrar={() => setPreguntar(null)}>
          <p>{preguntar.texto}</p>
        </Confirmar>
      )}
      {clave && <ClaveTemporal {...clave} onAnotada={anotada} />}

      <form className="card stack" onSubmit={crear}>
        <h2>Nuevo usuario</h2>
        <div className="grid2">
          <Campo etiqueta="Nombre" requerido>
            {(a) => (
              <input {...a} value={nuevo.first_name} onChange={(e) => escribir({ first_name: e.target.value })} />
            )}
          </Campo>
          <Campo etiqueta="Apellidos">
            {(a) => <input {...a} value={nuevo.last_name} onChange={(e) => escribir({ last_name: e.target.value })} />}
          </Campo>
          <Campo etiqueta="Usuario para entrar" requerido ayuda="Minúsculas, sin espacios. Ej.: ana.perez">
            {(a) => (
              <input
                {...a}
                autoCapitalize="off"
                value={nuevo.username}
                onChange={(e) => escribir({ username: e.target.value.toLowerCase().replace(/\s/g, '') })}
              />
            )}
          </Campo>
          <Campo etiqueta="Perfil" requerido>
            {(a) => (
              <SelectorPerfil
                {...a}
                valor={nuevo.perfil}
                opciones={opciones}
                onCambio={(v) => escribir({ perfil: v })}
              />
            )}
          </Campo>
          <Campo etiqueta="Cédula" ayuda={AYUDA_CEDULA}>
            {(a) => (
              <input
                {...a}
                inputMode="numeric"
                autoComplete="off"
                value={nuevo.cedula}
                onChange={(e) => escribir({ cedula: e.target.value.replace(/[^0-9]/g, '') })}
              />
            )}
          </Campo>
        </div>
        {error && (
          <p className="msg-error" role="alert">
            <Icono n="alerta" size={18} />
            {error}
          </p>
        )}
        <div>
          <button className="btn btn-pri" disabled={!nuevo.username || !nuevo.first_name}>
            <Icono n="mas" size={18} /> Crear usuario
          </button>
        </div>
      </form>

      <div className="card">
        <Tabla etiqueta="Usuarios" columnas={COLUMNAS}>
          {edicion.conFormulario(
            'usuario',
            lista,
            (u) => (
              <tr
                key={u.id}
                className={
                  [!u.activo && 'fila-inactiva', edicion.es('usuario', u.id) && 'fila-activa']
                    .filter(Boolean)
                    .join(' ') || undefined
                }
              >
                <td>
                  {u.first_name} {u.last_name}
                  {!u.activo && <span className="pill pill-gray"> Desactivado</span>}
                </td>
                <td>{u.username}</td>
                <td>{u.perfil_nombre}</td>
                <td>{u.cedula || '—'}</td>
                <td>{u.ultimo_ingreso ? fmtFecha(u.ultimo_ingreso) : '—'}</td>
                <td>
                  {puedeTocar(u) && u.id !== user.id && (
                    <div className="fila-izq">
                      <button
                        type="button"
                        className="btn btn-sec"
                        {...edicion.boton('usuario', u.id)}
                        onClick={() =>
                          edicion.abrir('usuario', u, nombreDe(u), {
                            first_name: u.first_name,
                            last_name: u.last_name,
                            perfil: u.perfil,
                            cedula: u.cedula,
                          })
                        }
                      >
                        Editar
                      </button>
                      <button
                        type="button"
                        className="btn btn-sec"
                        onClick={() => preguntarClave(u)}
                        disabled={edicion.es('usuario', u.id)}
                      >
                        Restablecer clave
                      </button>
                      <button
                        type="button"
                        className={'btn btn-sec' + (u.activo ? ' txt-bad' : '')}
                        onClick={() => (u.activo ? preguntarDesactivar(u) : accion(u, 'activar', 'Usuario activado.'))}
                        disabled={edicion.es('usuario', u.id)}
                      >
                        {u.activo ? 'Desactivar' : 'Activar'}
                      </button>
                      {u.eliminable && (
                        <button
                          type="button"
                          className="btn btn-sec txt-bad"
                          onClick={() => eliminar(u)}
                          disabled={edicion.es('usuario', u.id)}
                        >
                          Eliminar
                        </button>
                      )}
                    </div>
                  )}
                </td>
              </tr>
            ),
            editarUsuario,
          )}
        </Tabla>
      </div>
    </div>
  )
}
