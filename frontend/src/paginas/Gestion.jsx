import { useCallback, useEffect, useState } from 'react'
import { useAviso } from '../vivo/useAviso.js'
import { api } from '../api.js'
import { useApp } from '../contexto.jsx'
import { TIPOS } from '../util.js'
import { ConfigEmpresa, Unidades } from './ConfigEmpresa.jsx'
import Usuarios from './Usuarios.jsx'
import Proyectos from './Proyectos.jsx'
import Icono from '../componentes/Icono.jsx'

export default function Gestion() {
  const { puede } = useApp()
  const pestanas = [
    ['catalogo', 'Catálogo', 'catalogo.gestionar'],
    ['proyectos', 'Proyectos y clientes', 'proyectos.gestionar'],
    ['usuarios', 'Usuarios', 'usuarios.gestionar'],
    // Receptores del prototipo de remisiones: desaparecen con #46, cuando recibe quien escanea (D16)
    ['empleados', 'Receptores (prototipo)', 'usuarios.gestionar'],
    ['empresa', 'Empresa', 'configuracion.gestionar'],
    ['unidades', 'Unidades', 'configuracion.gestionar'],
  ].filter(([, , accion]) => puede(accion))
  const [tab, setTab] = useState(pestanas[0]?.[0])
  if (!pestanas.length)
    return (
      <p className="msg-error">
        <Icono n="alerta" size={18} />
        Tu perfil no administra catálogo, proyectos, personas ni la configuración.
      </p>
    )
  return (
    <div className="stack">
      <div className="cab-pagina">
        <h1>Gestión</h1>
        <p className="muted">Catálogo, proyectos, personas y configuración de la empresa.</p>
      </div>
      <div className="tabs" role="tablist">
        {pestanas.map(([k, t]) => (
          <button
            key={k}
            role="tab"
            aria-selected={tab === k}
            className={tab === k ? 'activa' : ''}
            onClick={() => setTab(k)}
          >
            {t}
          </button>
        ))}
      </div>
      {tab === 'catalogo' && <Catalogo />}
      {tab === 'usuarios' && <Usuarios />}
      {tab === 'empresa' && <ConfigEmpresa />}
      {tab === 'unidades' && <Unidades />}
      {tab === 'proyectos' && <Proyectos />}
      {tab === 'empleados' && (
        <Simple
          ruta="/empleados/"
          campos={[
            ['nombre', 'Nombre completo'],
            ['cedula', 'Cédula'],
          ]}
        />
      )}
    </div>
  )
}

// Vista previa del importador (#67): qué pasaría, sin haber cambiado nada todavía
function VistaPrevia({ previa, ocupado, onAplicar }) {
  const r = previa.resumen
  const conErrores = r.errores > 0
  // Archivar en masa se confirma a mano con el número exacto (AUD-03); el servidor lo vuelve a comparar
  const [confirma, setConfirma] = useState(false)
  const falta = r.a_archivar > 0 && !confirma
  return (
    <div className="stack-sm" role="status">
      <p>
        <strong>{r.filas}</strong> filas: <strong>{r.nuevos}</strong> nuevos, <strong>{r.actualizados}</strong>{' '}
        actualizados, {r.sin_cambios} sin cambios
        {r.a_archivar > 0 && (
          <>
            , <strong>{r.a_archivar}</strong> se archivarían
          </>
        )}
        {conErrores && (
          <>
            , <strong className="txt-bad">{r.errores} con error</strong>
          </>
        )}
        .
      </p>
      {conErrores && (
        <>
          <p className="msg-error">
            Corrige estas filas en el archivo y revísalo de nuevo: no se aplica nada a medias.
          </p>
          <table className="tabla">
            <thead>
              <tr>
                <th>Fila</th>
                <th>Código</th>
                <th>Problema</th>
              </tr>
            </thead>
            <tbody>
              {previa.errores.map((e) => (
                <tr key={e.fila}>
                  <td>{e.fila}</td>
                  <td>{e.codigo || '—'}</td>
                  <td>{e.motivo}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
      {!conErrores && previa.muestra.length > 0 && (
        <details>
          <summary>Ver ejemplos de cambios ({previa.muestra.length})</summary>
          <ul className="lista-accesos">
            {previa.muestra.map((m) => (
              <li key={m.codigo}>
                <strong>{m.codigo}</strong> {m.nombre} ·{' '}
                {m.accion === 'nuevo'
                  ? 'nuevo'
                  : Object.entries(m.cambios)
                      .map(([k, [a, b]]) => `${k}: ${a} → ${b}`)
                      .join('; ')}
              </li>
            ))}
          </ul>
        </details>
      )}
      {!conErrores && r.a_archivar > 0 && (
        <label className="check">
          <input type="checkbox" checked={confirma} onChange={(e) => setConfirma(e.target.checked)} />
          Confirmo archivar {r.a_archivar} elemento(s) que no están en el archivo
        </label>
      )}
      {!conErrores && (
        <div>
          <button
            type="button"
            className="btn btn-pri"
            disabled={ocupado || falta}
            onClick={() => onAplicar(r.a_archivar)}
          >
            {ocupado ? 'Aplicando…' : 'Aplicar importación'}
          </button>
        </div>
      )}
    </div>
  )
}

function Catalogo() {
  const { avisar, cargarMaestros, maestros } = useApp()
  const [q, setQ] = useState('')
  const [tipo, setTipo] = useState('')
  const [datos, setDatos] = useState({ results: [], count: 0, next: null })
  const [nuevo, setNuevo] = useState({
    codigo: '',
    nombre: '',
    grupo_nombre: '',
    unidad: 'UNIDAD',
    tipo: 'HERRAMIENTA',
  })
  const [archivo, setArchivo] = useState(null)
  const [desactivar, setDesactivar] = useState(false)
  const [resultado, setResultado] = useState('')
  const [previa, setPrevia] = useState(null) // análisis del archivo antes de aplicar (#67)
  const [ocupado, setOcupado] = useState(false)

  const cargar = useCallback(() => {
    const p = new URLSearchParams({ todos: '1' })
    if (q) p.set('search', q)
    if (tipo) p.set('tipo', tipo)
    api
      .get('/materiales/?' + p)
      .then(setDatos)
      .catch((e) => avisar(e.message, 'error'))
  }, [q, tipo, avisar])
  useAviso(['catalogo.cambio'], () => cargar()) // otra persona cambió el catálogo (#66)
  useEffect(() => {
    const t = setTimeout(cargar, 250)
    return () => clearTimeout(t)
  }, [cargar])

  async function cambiar(m, campo, valor) {
    try {
      const r = await api.patch(`/materiales/${m.id}/`, { [campo]: valor })
      setDatos((d) => ({ ...d, results: d.results.map((x) => (x.id === m.id ? r : x)) }))
      cargarMaestros()
    } catch (e) {
      avisar(e.message, 'error')
    }
  }

  async function crear(e) {
    e.preventDefault()
    try {
      await api.post('/materiales/', nuevo)
      avisar('Ítem creado.')
      setNuevo({ ...nuevo, codigo: '', nombre: '' })
      cargar()
      cargarMaestros()
    } catch (err) {
      avisar(err.message, 'error')
    }
  }

  function formulario(vistaPrevia, confirmarArchivar) {
    const f = new FormData()
    f.append('archivo', archivo)
    f.append('desactivar_faltantes', desactivar ? '1' : '')
    if (vistaPrevia) f.append('vista_previa', '1')
    if (confirmarArchivar) f.append('confirmar_archivar', String(confirmarArchivar))
    return f
  }

  // Paso 1: revisar el archivo sin cambiar nada
  async function revisar(e) {
    e.preventDefault()
    if (!archivo) return
    setOcupado(true)
    setResultado('')
    try {
      setPrevia(await api.upload('/catalogo/importar/', formulario(true)))
    } catch (err) {
      setPrevia(null)
      setResultado('Error: ' + err.message)
    } finally {
      setOcupado(false)
    }
  }

  // Paso 2: aplicar (el servidor vuelve a revisar y no aplica si hay filas con error)
  async function aplicar(confirmarArchivar) {
    setOcupado(true)
    try {
      const r = await api.upload('/catalogo/importar/', formulario(false, confirmarArchivar))
      setResultado(
        `Importación lista: ${r.creados} nuevos, ${r.actualizados} actualizados, ${r.desactivados} archivados.`,
      )
      setPrevia(null)
      setArchivo(null)
      cargar()
      cargarMaestros()
    } catch (err) {
      setResultado('Error: ' + err.message)
    } finally {
      setOcupado(false)
    }
  }

  return (
    <>
      <section className="card stack-sm">
        <h2>Importar catálogo (Excel o CSV)</h2>
        <p className="ayuda">
          Columnas: <code>codigo</code>, <code>nombre</code>, <code>grupo</code>, <code>unidad</code> y, opcional,{' '}
          <code>tipo</code> (MATERIAL, HERRAMIENTA o EQUIPO). También sirve el archivo del sistema contable. Primero se
          revisa sin cambiar nada; actualiza por código y nunca borra.
        </p>
        <form onSubmit={revisar} className="fila-form">
          <input
            type="file"
            aria-label="Archivo del catálogo (Excel o CSV)"
            accept=".xls,.xlsx,.xlsm,.csv"
            onChange={(e) => {
              setArchivo(e.target.files[0])
              setPrevia(null)
            }}
            data-testid="archivo"
          />
          <label className="check">
            <input
              type="checkbox"
              checked={desactivar}
              onChange={(e) => {
                setDesactivar(e.target.checked)
                setPrevia(null)
              }}
            />{' '}
            Archivar los que no vengan en el archivo
          </label>
          <button className="btn btn-sec" disabled={!archivo || ocupado}>
            Revisar archivo
          </button>
        </form>
        {previa && <VistaPrevia previa={previa} ocupado={ocupado} onAplicar={aplicar} />}
        {resultado && (
          <p className={resultado.startsWith('Error') ? 'msg-error' : 'msg-ok'} role="status">
            {resultado}
          </p>
        )}
      </section>

      <section className="card stack-sm">
        <h2>Nuevo ítem (por ejemplo, una herramienta sin código impreso)</h2>
        <form onSubmit={crear} className="grid-form">
          <label>
            Código
            <input value={nuevo.codigo} onChange={(e) => setNuevo({ ...nuevo, codigo: e.target.value })} required />
          </label>
          <label>
            Nombre
            <input value={nuevo.nombre} onChange={(e) => setNuevo({ ...nuevo, nombre: e.target.value })} required />
          </label>
          <label>
            Grupo
            <input
              value={nuevo.grupo_nombre}
              onChange={(e) => setNuevo({ ...nuevo, grupo_nombre: e.target.value })}
              placeholder="VARIOS"
            />
          </label>
          <label>
            Unidad
            <select value={nuevo.unidad} onChange={(e) => setNuevo({ ...nuevo, unidad: e.target.value })}>
              {maestros.unidades.map((u) => (
                <option key={u.codigo} value={u.codigo}>
                  {u.nombre} ({u.codigo})
                </option>
              ))}
            </select>
          </label>
          <label>
            Tipo
            <select value={nuevo.tipo} onChange={(e) => setNuevo({ ...nuevo, tipo: e.target.value })}>
              {Object.entries(TIPOS).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          </label>
          <button className="btn btn-pri">Crear</button>
        </form>
      </section>

      <section className="stack-sm">
        <div className="filtros card">
          <label>
            Buscar
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Código o nombre" />
          </label>
          <label>
            Tipo
            <select value={tipo} onChange={(e) => setTipo(e.target.value)}>
              <option value="">Todos</option>
              {Object.entries(TIPOS).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          </label>
        </div>
        <p className="ayuda">
          {datos.count} ítem(s). Cambia el tipo para que herramientas y equipos se rastreen hasta su devolución.
        </p>
        <div className="tabla-scroll card" role="region" aria-label="Catálogo de ítems" tabIndex={0}>
          <table className="tabla">
            <thead>
              <tr>
                <th>Código</th>
                <th>Nombre</th>
                <th>Grupo</th>
                <th>Unidad</th>
                <th>Tipo</th>
                <th>Activo</th>
              </tr>
            </thead>
            <tbody>
              {datos.results.map((m) => (
                <tr key={m.id} className={m.activo ? '' : 'inactivo'}>
                  <td>{m.codigo}</td>
                  <td>{m.nombre}</td>
                  <td>{m.grupo}</td>
                  <td>{m.unidad}</td>
                  <td>
                    <select
                      value={m.tipo}
                      onChange={(e) => cambiar(m, 'tipo', e.target.value)}
                      aria-label={`Tipo de ${m.nombre}`}
                    >
                      {Object.entries(TIPOS).map(([k, v]) => (
                        <option key={k} value={k}>
                          {v}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td>
                    <input
                      type="checkbox"
                      checked={m.activo}
                      // Desmarcar = archivar: el elemento sigue en los documentos viejos, pero no se puede elegir
                      onChange={(e) => cambiar(m, 'activo', e.target.checked)}
                      aria-label={`Activo ${m.nombre}`}
                    />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {datos.next && (
          <button
            className="btn btn-sec"
            onClick={async () => {
              const r = await api.get('/materiales/' + new URL(datos.next).search)
              setDatos((d) => ({ ...r, results: [...d.results, ...r.results] }))
            }}
          >
            Cargar más
          </button>
        )}
      </section>
    </>
  )
}

function Simple({ ruta, campos }) {
  const { avisar, cargarMaestros } = useApp()
  const [lista, setLista] = useState([])
  const [form, setForm] = useState({})
  const cargar = useCallback(
    () =>
      api
        .get(ruta + '?todos=1')
        .then(setLista)
        .catch((e) => avisar(e.message, 'error')),
    [ruta, avisar],
  )
  useEffect(() => {
    cargar()
  }, [cargar])

  async function crear(e) {
    e.preventDefault()
    try {
      await api.post(ruta, form)
      setForm({})
      avisar('Creado.')
      cargar()
      cargarMaestros()
    } catch (err) {
      avisar(err.message, 'error')
    }
  }
  async function alternar(x) {
    try {
      await api.patch(`${ruta}${x.id}/`, { activo: !x.activo })
      cargar()
      cargarMaestros()
    } catch (err) {
      avisar(err.message, 'error')
    }
  }
  return (
    <>
      <section className="card">
        <form onSubmit={crear} className="grid-form">
          {campos.map(([k, t]) => (
            <label key={k}>
              {t}
              <input value={form[k] || ''} onChange={(e) => setForm({ ...form, [k]: e.target.value })} required />
            </label>
          ))}
          <button className="btn btn-pri">Agregar</button>
        </form>
      </section>
      <section className="card tabla-scroll" role="region" aria-label="Listado" tabIndex={0}>
        <table className="tabla">
          <thead>
            <tr>
              {campos.map(([k, t]) => (
                <th key={k}>{t}</th>
              ))}
              <th>Activo</th>
            </tr>
          </thead>
          <tbody>
            {lista.map((x) => (
              <tr key={x.id} className={x.activo ? '' : 'inactivo'}>
                {campos.map(([k]) => (
                  <td key={k}>{x[k]}</td>
                ))}
                <td>
                  <input
                    type="checkbox"
                    checked={x.activo}
                    onChange={() => alternar(x)}
                    aria-label={`Activo ${x.nombre}`}
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </>
  )
}
