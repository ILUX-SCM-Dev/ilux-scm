import { useCallback, useEffect, useState } from 'react'
import { api, descargar } from '../api.js'
import { useApp } from '../contexto.jsx'
import Icono from '../componentes/Icono.jsx'
import Marca from '../componentes/Marca.jsx'
import { Campo, CampoEntero, CampoFecha, CampoSiNo } from '../componentes/campos/index.js'

// Configuración de la empresa (#63, D19, D20). Solo el administrador; cada cambio queda en la bitácora.
const TEXTOS = [
  ['nombre', 'Nombre de la empresa'],
  ['nit', 'NIT'],
  ['direccion', 'Dirección'],
  ['telefono', 'Teléfono'],
  ['correo', 'Correo'],
]

export function ConfigEmpresa() {
  const { avisar, cargarEmpresa, empresa: publica } = useApp()
  const [e, setE] = useState(null)
  const [error, setError] = useState('')
  const [ocupado, setOcupado] = useState(false)

  const cargar = useCallback(() => api.get('/configuracion/').then(setE), [])
  useEffect(() => {
    cargar().catch((err) => setError(err.message))
  }, [cargar])

  const poner = (k) => (v) => setE((a) => ({ ...a, [k]: v }))

  async function guardar(ev) {
    ev.preventDefault()
    setOcupado(true)
    setError('')
    try {
      setE(await api.patch('/configuracion/', e))
      await cargarEmpresa()
      avisar('Configuración guardada.')
    } catch (err) {
      if (err.status === 409) {
        await cargar()
        setError('Alguien más cambió la configuración. Se cargó lo último: revisa y guarda de nuevo.')
      } else setError(err.message)
    } finally {
      setOcupado(false)
    }
  }

  async function subirLogo(ev) {
    const archivo = ev.target.files?.[0]
    ev.target.value = ''
    if (!archivo) return
    const form = new FormData()
    form.append('logo', archivo)
    try {
      const r = await api.reemplazar('/configuracion/logo/', form)
      // Solo se actualiza el logo y la versión: lo que se esté escribiendo en el formulario no se pierde
      setE((a) => ({ ...a, tiene_logo: r.tiene_logo, version: r.version }))
      await cargarEmpresa()
      avisar('Logo actualizado.')
    } catch (err) {
      avisar(err.message, 'error')
    }
  }

  async function quitarLogo() {
    try {
      const r = await api.del('/configuracion/logo/')
      setE((a) => ({ ...a, tiene_logo: r.tiene_logo, version: r.version }))
      await cargarEmpresa()
      avisar('Logo quitado.')
    } catch (err) {
      avisar(err.message, 'error')
    }
  }

  if (!e) return error ? <p className="msg-error">{error}</p> : <p className="muted">Cargando…</p>

  // «Guardar» va dentro del formulario, junto a lo que guarda; los números y la exportación son aparte (AUD-101)
  return (
    <div className="stack">
      <form className="stack" onSubmit={guardar}>
        <section className="card stack">
          <h2>Identidad</h2>
          <div className="grid2">
            {TEXTOS.map(([k, etiqueta]) => (
              <Campo key={k} etiqueta={etiqueta} requerido={k === 'nombre'}>
                {(a11y) => (
                  <input
                    {...a11y}
                    type={k === 'correo' ? 'email' : 'text'}
                    value={e[k] || ''}
                    onChange={(x) => poner(k)(x.target.value)}
                  />
                )}
              </Campo>
            ))}
            <Campo
              etiqueta="Color principal"
              ayuda="Relleno de botones y menú. El texto encima es oscuro: usa un color claro."
            >
              {(a11y) => (
                <div className="fila-izq">
                  <input
                    type="color"
                    aria-label="Elegir color"
                    value={e.color_principal}
                    onChange={(x) => poner('color_principal')(x.target.value.toUpperCase())}
                    style={{ width: 56, padding: 4 }}
                  />
                  <input
                    {...a11y}
                    value={e.color_principal}
                    onChange={(x) => poner('color_principal')(x.target.value)}
                  />
                </div>
              )}
            </Campo>
          </div>
          <div className="stack">
            <span className="campo-etiqueta">Logo</span>
            <div className="fila-izq">
              <Marca empresa={publica} className="logo-vista" />
              <label className="btn btn-sec">
                <Icono n="mas" size={18} /> {e.tiene_logo ? 'Cambiar logo' : 'Subir logo'}
                <input type="file" accept="image/png,image/jpeg" onChange={subirLogo} className="oculto-visual" />
              </label>
              {e.tiene_logo && (
                <button type="button" className="btn btn-sec txt-bad" onClick={quitarLogo}>
                  Quitar logo
                </button>
              )}
            </div>
            <p className="ayuda">PNG o JPEG, hasta 512 KB. Sale en la app, en el inicio de sesión y en los PDF.</p>
          </div>
        </section>

        <section className="card stack">
          <h2>Formato de la remisión</h2>
          <div className="grid2">
            <Campo etiqueta="Código del formato" ayuda="Por ejemplo OP-I-F-01">
              {(a11y) => (
                <input
                  {...a11y}
                  value={e.formato_remision_codigo}
                  onChange={(x) => poner('formato_remision_codigo')(x.target.value)}
                />
              )}
            </Campo>
            <Campo etiqueta="Versión">
              {(a11y) => (
                <input
                  {...a11y}
                  value={e.formato_remision_version}
                  onChange={(x) => poner('formato_remision_version')(x.target.value)}
                />
              )}
            </Campo>
            <CampoFecha
              etiqueta="Vigencia"
              valor={e.formato_remision_vigencia}
              onCambio={poner('formato_remision_vigencia')}
            />
          </div>
        </section>

        <section className="card stack">
          <h2>Formato de la solicitud</h2>
          <div className="grid2">
            <Campo etiqueta="Código del formato" ayuda="El que asigna el sistema de gestión de la empresa">
              {(a11y) => (
                <input
                  {...a11y}
                  value={e.formato_solicitud_codigo}
                  onChange={(x) => poner('formato_solicitud_codigo')(x.target.value)}
                />
              )}
            </Campo>
            <Campo etiqueta="Versión">
              {(a11y) => (
                <input
                  {...a11y}
                  value={e.formato_solicitud_version}
                  onChange={(x) => poner('formato_solicitud_version')(x.target.value)}
                />
              )}
            </Campo>
            <CampoFecha
              etiqueta="Vigencia"
              valor={e.formato_solicitud_vigencia}
              onCambio={poner('formato_solicitud_vigencia')}
            />
          </div>
        </section>

        <section className="card stack">
          <h2>Formato del soporte de recepción</h2>
          <div className="grid2">
            <Campo etiqueta="Código del formato" ayuda="El que asigna el sistema de gestión de la empresa">
              {(a11y) => (
                <input
                  {...a11y}
                  value={e.formato_recepcion_codigo}
                  onChange={(x) => poner('formato_recepcion_codigo')(x.target.value)}
                />
              )}
            </Campo>
            <Campo etiqueta="Versión">
              {(a11y) => (
                <input
                  {...a11y}
                  value={e.formato_recepcion_version}
                  onChange={(x) => poner('formato_recepcion_version')(x.target.value)}
                />
              )}
            </Campo>
            <CampoFecha
              etiqueta="Vigencia"
              valor={e.formato_recepcion_vigencia}
              onCambio={poner('formato_recepcion_vigencia')}
            />
          </div>
        </section>

        <section className="card stack">
          <h2>Consecutivos y flujo</h2>
          <div className="grid2">
            <Campo etiqueta="Prefijo de las solicitudes" ayuda="Ej.: SOL → SOL-2027-0001">
              {(a11y) => (
                <input
                  {...a11y}
                  value={e.prefijo_solicitud}
                  onChange={(x) => poner('prefijo_solicitud')(x.target.value.toUpperCase())}
                />
              )}
            </Campo>
            <CampoEntero
              etiqueta="Dígitos del número de remisión"
              valor={e.digitos_remision}
              onCambio={poner('digitos_remision')}
              min={3}
              max={8}
            />
            <CampoEntero
              etiqueta="Horas que dura una sesión"
              valor={e.sesion_horas}
              onCambio={poner('sesion_horas')}
              min={1}
              max={24}
              ayuda="Aplica a los inicios de sesión nuevos."
            />
            <CampoSiNo
              etiqueta="¿El número de solicitud vuelve a 0001 cada año?"
              valor={e.solicitud_reinicia_anual}
              onCambio={poner('solicitud_reinicia_anual')}
              ayuda="Sí: SOL-2027-0001, SOL-2028-0001. No: SOL-00001 sin año."
            />
            <CampoSiNo
              etiqueta="¿Con la casilla Cotización se pide la aprobación del cliente?"
              valor={e.aprobacion_cliente_con_cotizacion}
              onCambio={poner('aprobacion_cliente_con_cotizacion')}
            />
            <CampoSiNo
              etiqueta="¿Almacén puede hacer remisiones manuales otro día?"
              valor={e.remision_manual}
              onCambio={poner('remision_manual')}
            />
          </div>
        </section>

        {error && (
          <p className="msg-error" role="alert">
            <Icono n="alerta" size={18} />
            {error}
          </p>
        )}
        <div>
          <button className="btn btn-pri" disabled={ocupado}>
            {ocupado ? 'Guardando…' : 'Guardar configuración'}
          </button>
        </div>
      </form>
      <Consecutivos />

      <section className="card stack">
        <h2>Exportar todos los datos</h2>
        <p className="ayuda">
          Un Excel con la empresa, unidades, catálogo, proyectos, usuarios (sin contraseñas), remisiones con sus ítems y
          la bitácora. Queda registrado en la bitácora.
        </p>
        <div>
          <button
            type="button"
            className="btn btn-sec"
            onClick={() => descargar('/exportar/', 'SCM_exportacion.xlsx').catch((err) => avisar(err.message, 'error'))}
          >
            Descargar Excel
          </button>
        </div>
      </section>
    </div>
  )
}

// Próximo número de cada serie (#22). El administrador lo puede mover solo hacia adelante (D7, D9)
function Consecutivos() {
  const { avisar } = useApp()
  const [estado, setEstado] = useState(null)
  const [nuevo, setNuevo] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => {
    api
      .get('/consecutivos/')
      .then(setEstado)
      .catch(() => {})
  }, [])

  async function fijar() {
    setError('')
    try {
      setEstado(await api.post('/consecutivos/', { tipo: 'REMISION', siguiente: nuevo }))
      setNuevo(null)
      avisar('Próximo número de remisión actualizado.')
    } catch (err) {
      setError(err.message)
    }
  }

  if (!estado) return null
  return (
    <section className="card stack">
      <h2>Números</h2>
      <p>
        Próxima solicitud: <strong>{estado.solicitud.texto}</strong> · Próxima remisión:{' '}
        <strong>{estado.remision.texto}</strong>
      </p>
      <div className="fila-izq fila-campo-boton">
        <CampoEntero
          etiqueta="Fijar el próximo número de remisión"
          valor={nuevo}
          onCambio={setNuevo}
          min={estado.remision.siguiente + 1}
          error={error}
          ayuda="Para seguir la numeración de las remisiones de papel. Solo hacia adelante: un número usado no se repite."
        />
        <button type="button" className="btn btn-sec" disabled={!nuevo} onClick={fijar}>
          Fijar
        </button>
      </div>
    </section>
  )
}

export function Unidades() {
  const { avisar, cargarMaestros } = useApp()
  const [lista, setLista] = useState([])
  const [nueva, setNueva] = useState({ codigo: '', nombre: '', admite_decimales: false })
  const cargar = useCallback(() => api.get('/unidades/?todas=1').then(setLista), [])
  useEffect(() => {
    cargar().catch(() => {})
  }, [cargar])

  async function cambiar(u, datos) {
    try {
      await api.patch(`/unidades/${u.id}/`, datos)
      await Promise.all([cargar(), cargarMaestros()])
    } catch (err) {
      avisar(err.message, 'error')
    }
  }

  async function crear(ev) {
    ev.preventDefault()
    try {
      await api.post('/unidades/', { ...nueva, activa: true })
      setNueva({ codigo: '', nombre: '', admite_decimales: false })
      await Promise.all([cargar(), cargarMaestros()])
      avisar('Unidad creada.')
    } catch (err) {
      avisar(err.message, 'error')
    }
  }

  return (
    <div className="stack">
      <form className="card grid2" onSubmit={crear}>
        <Campo etiqueta="Código" ayuda="Corto y en mayúsculas: MT, KG, CJ">
          {(a11y) => (
            <input
              {...a11y}
              value={nueva.codigo}
              maxLength={10}
              onChange={(x) => setNueva({ ...nueva, codigo: x.target.value.toUpperCase() })}
            />
          )}
        </Campo>
        <Campo etiqueta="Nombre">
          {(a11y) => (
            <input {...a11y} value={nueva.nombre} onChange={(x) => setNueva({ ...nueva, nombre: x.target.value })} />
          )}
        </Campo>
        <CampoSiNo
          etiqueta="¿Admite decimales?"
          valor={nueva.admite_decimales}
          onCambio={(v) => setNueva({ ...nueva, admite_decimales: v })}
        />
        <div style={{ alignSelf: 'end' }}>
          <button className="btn btn-pri" disabled={!nueva.codigo || !nueva.nombre}>
            <Icono n="mas" size={18} /> Agregar unidad
          </button>
        </div>
      </form>
      <div className="card">
        <div className="tabla-scroll" role="region" aria-label="Unidades" tabIndex={0}>
          <table className="tabla">
            <thead>
              <tr>
                <th>Código</th>
                <th>Nombre</th>
                <th>Decimales</th>
                <th>Estado</th>
              </tr>
            </thead>
            <tbody>
              {lista.map((u) => (
                <tr key={u.id}>
                  <td>{u.codigo}</td>
                  <td>{u.nombre}</td>
                  <td>
                    <label className="check">
                      <input
                        type="checkbox"
                        checked={u.admite_decimales}
                        onChange={() => cambiar(u, { admite_decimales: !u.admite_decimales })}
                      />
                      {u.admite_decimales ? 'Sí' : 'No'}
                    </label>
                  </td>
                  <td>
                    <button type="button" className="btn btn-sec" onClick={() => cambiar(u, { activa: !u.activa })}>
                      {u.activa ? 'Desactivar' : 'Activar'}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
