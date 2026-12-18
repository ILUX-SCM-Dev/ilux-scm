import { useCallback, useEffect, useState } from 'react'
import { api } from '../api.js'
import { useApp } from '../contexto.jsx'
import { useAviso } from '../vivo/useAviso.js'
import Icono from '../componentes/Icono.jsx'
import { Campo, ListaBusqueda } from '../componentes/campos/index.js'

// Proyectos y clientes (#65, D21): la líder y el administrador los crean, editan y archivan aquí.
// Nada con historial se borra: se archiva y deja de salir en las listas. La API vuelve a revisarlo todo.
const PROY_VACIO = { nombre: '', codigo: '', cliente: null }
const CLI_VACIO = { nombre: '', nit: '' }

export default function Proyectos() {
  const { avisar, cargarMaestros } = useApp()
  const [clientes, setClientes] = useState([])
  const [proyectos, setProyectos] = useState([])
  const [q, setQ] = useState('')
  const [verArchivados, setVerArchivados] = useState(false)
  const [nuevo, setNuevo] = useState(PROY_VACIO)
  const [nuevoCli, setNuevoCli] = useState(CLI_VACIO)
  const [editando, setEditando] = useState(null) // { tipo: 'proyecto' | 'cliente', ...datos }
  const [error, setError] = useState('')

  const cargarClientes = useCallback(
    () =>
      api
        .get('/clientes/?todos=1')
        .then(setClientes)
        .catch((e) => avisar(e.message, 'error')),
    [avisar],
  )
  const cargarProyectos = useCallback(() => {
    const p = new URLSearchParams({ archivado: verArchivados ? '1' : '0' })
    if (q.trim()) p.set('q', q.trim())
    return api
      .get('/proyectos/?' + p)
      .then(setProyectos)
      .catch((e) => avisar(e.message, 'error'))
  }, [q, verArchivados, avisar])

  useEffect(() => {
    cargarClientes()
  }, [cargarClientes])
  useEffect(() => {
    const t = setTimeout(cargarProyectos, 250)
    return () => clearTimeout(t)
  }, [cargarProyectos])

  // Otra persona cambió proyectos o clientes: se vuelve a pedir la lista (#66)
  useAviso(['proyectos.cambio'], () => {
    cargarClientes()
    cargarProyectos()
  })

  const opcionesCliente = clientes
    .filter((c) => !c.archivado)
    .map((c) => ({ valor: c.id, etiqueta: c.nombre, detalle: c.nit ? `NIT ${c.nit}` : undefined }))

  async function refrescar() {
    await Promise.all([cargarClientes(), cargarProyectos()])
    cargarMaestros() // la copia del celular para elegir proyecto sin señal
  }

  async function ejecutar(promesa, mensaje) {
    try {
      await promesa
      await refrescar()
      avisar(mensaje)
      return true
    } catch (err) {
      avisar(err.message, 'error')
      if (err.codigo === 'version') {
        setEditando(null) // alguien más lo cambió: se recarga lo último
        await refrescar()
      }
      return false
    }
  }

  async function crearProyecto(e) {
    e.preventDefault()
    setError('')
    try {
      await api.post('/proyectos/', nuevo)
      setNuevo(PROY_VACIO)
      await refrescar()
      avisar('Proyecto creado.')
    } catch (err) {
      setError(err.message)
    }
  }

  async function crearCliente(e) {
    e.preventDefault()
    if (await ejecutar(api.post('/clientes/', nuevoCli), 'Cliente creado.')) setNuevoCli(CLI_VACIO)
  }

  async function guardarEdicion(e) {
    e.preventDefault()
    const { tipo, id, ...d } = editando
    // Se manda la versión que se estaba viendo: si otra persona lo cambió, el servidor responde 409 (AUD-07)
    const datos =
      tipo === 'proyecto'
        ? { nombre: d.nombre, codigo: d.codigo, cliente: d.cliente, version: d.version }
        : { nombre: d.nombre, nit: d.nit, version: d.version }
    if (await ejecutar(api.patch(`/${tipo}s/${id}/`, datos), 'Cambios guardados.')) setEditando(null)
  }

  // Solo lo creado por error que nada usa (18 dic). Si ya se usó, el servidor responde y se sugiere archivar
  const eliminar = (tipo, x) =>
    window.confirm(`¿Eliminar «${x.nombre}»? Solo se puede si nunca se usó; si ya se usó, archívalo.`) &&
    ejecutar(api.del(`/${tipo}s/${x.id}/`), 'Eliminado.')

  const archivar = (tipo, x) =>
    ejecutar(
      api.patch(`/${tipo}s/${x.id}/`, { archivado: !x.archivado, version: x.version }),
      x.archivado ? 'Reactivado.' : 'Archivado: ya no sale en las listas, pero su historial se conserva.',
    )

  return (
    <div className="stack">
      {editando && (
        <form className="card stack" onSubmit={guardarEdicion} aria-label={`Editar ${editando.nombre}`}>
          <h2>Editar {editando.tipo === 'proyecto' ? 'proyecto' : 'cliente'}</h2>
          <div className="grid2">
            <Campo etiqueta="Nombre" requerido>
              {(a) => (
                <input
                  {...a}
                  value={editando.nombre}
                  onChange={(e) => setEditando({ ...editando, nombre: e.target.value })}
                />
              )}
            </Campo>
            {editando.tipo === 'proyecto' ? (
              <>
                <Campo etiqueta="Número del proyecto" ayuda="Opcional. No se repite entre proyectos.">
                  {(a) => (
                    <input
                      {...a}
                      value={editando.codigo}
                      onChange={(e) => setEditando({ ...editando, codigo: e.target.value })}
                    />
                  )}
                </Campo>
                <ListaBusqueda
                  etiqueta="Cliente"
                  requerido
                  minLetras={1}
                  opciones={opcionesCliente}
                  valor={editando.cliente}
                  etiquetaActual={editando.cliente_nombre}
                  onCambio={(v) => setEditando({ ...editando, cliente: v })}
                />
              </>
            ) : (
              <Campo etiqueta="NIT">
                {(a) => (
                  <input
                    {...a}
                    value={editando.nit}
                    onChange={(e) => setEditando({ ...editando, nit: e.target.value })}
                  />
                )}
              </Campo>
            )}
          </div>
          <div className="fila-izq">
            <button
              className="btn btn-pri"
              disabled={!editando.nombre.trim() || (editando.tipo === 'proyecto' && !editando.cliente)}
            >
              Guardar
            </button>
            <button type="button" className="btn btn-sec" onClick={() => setEditando(null)}>
              Cancelar
            </button>
          </div>
        </form>
      )}

      <form className="card stack" onSubmit={crearProyecto}>
        <h2>Nuevo proyecto</h2>
        <div className="grid2">
          <Campo etiqueta="Nombre del proyecto" requerido>
            {(a) => (
              <input {...a} value={nuevo.nombre} onChange={(e) => setNuevo({ ...nuevo, nombre: e.target.value })} />
            )}
          </Campo>
          <Campo etiqueta="Número del proyecto" ayuda="Opcional. No se repite entre proyectos.">
            {(a) => (
              <input {...a} value={nuevo.codigo} onChange={(e) => setNuevo({ ...nuevo, codigo: e.target.value })} />
            )}
          </Campo>
          <ListaBusqueda
            etiqueta="Cliente"
            requerido
            minLetras={1}
            opciones={opcionesCliente}
            valor={nuevo.cliente}
            onCambio={(v) => setNuevo({ ...nuevo, cliente: v })}
            ayuda={opcionesCliente.length ? undefined : 'Primero crea el cliente abajo.'}
          />
        </div>
        {error && (
          <p className="msg-error" role="alert">
            <Icono n="alerta" size={18} />
            {error}
          </p>
        )}
        <div>
          <button className="btn btn-pri" disabled={!nuevo.nombre.trim() || !nuevo.cliente}>
            <Icono n="mas" size={18} /> Crear proyecto
          </button>
        </div>
      </form>

      <section className="card stack">
        <div className="fila-form">
          <input
            type="search"
            aria-label="Buscar proyecto"
            placeholder="Buscar por nombre, número o cliente…"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
          <label className="check">
            <input type="checkbox" checked={verArchivados} onChange={(e) => setVerArchivados(e.target.checked)} />
            Ver archivados
          </label>
        </div>
        <div className="tabla-scroll" role="region" aria-label="Proyectos" tabIndex={0}>
          <table className="tabla">
            <thead>
              <tr>
                <th>Proyecto</th>
                <th>Número</th>
                <th>Cliente</th>
                <th>Acciones</th>
              </tr>
            </thead>
            <tbody>
              {proyectos.map((p) => (
                <tr key={p.id} className={p.archivado ? 'fila-inactiva' : undefined}>
                  <td>
                    {p.nombre}
                    {p.archivado && <span className="pill pill-gray"> Archivado</span>}
                  </td>
                  <td>{p.codigo || '—'}</td>
                  <td>{p.cliente_nombre}</td>
                  <td>
                    <div className="fila-izq">
                      <button
                        type="button"
                        className="btn btn-sec"
                        onClick={() => setEditando({ tipo: 'proyecto', ...p })}
                      >
                        Editar
                      </button>
                      <button type="button" className="btn btn-sec" onClick={() => archivar('proyecto', p)}>
                        {p.archivado ? 'Reactivar' : 'Archivar'}
                      </button>
                      <button type="button" className="btn btn-sec txt-bad" onClick={() => eliminar('proyecto', p)}>
                        Eliminar
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
              {!proyectos.length && (
                <tr>
                  <td colSpan={4} className="muted">
                    {verArchivados ? 'No hay proyectos archivados.' : 'No hay proyectos que coincidan.'}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      <form className="card stack" onSubmit={crearCliente}>
        <h2>Clientes</h2>
        <div className="grid2">
          <Campo etiqueta="Nombre del cliente" requerido>
            {(a) => (
              <input
                {...a}
                value={nuevoCli.nombre}
                onChange={(e) => setNuevoCli({ ...nuevoCli, nombre: e.target.value })}
              />
            )}
          </Campo>
          <Campo etiqueta="NIT">
            {(a) => (
              <input {...a} value={nuevoCli.nit} onChange={(e) => setNuevoCli({ ...nuevoCli, nit: e.target.value })} />
            )}
          </Campo>
        </div>
        <div>
          <button className="btn btn-pri" disabled={!nuevoCli.nombre.trim()}>
            <Icono n="mas" size={18} /> Crear cliente
          </button>
        </div>
        <div className="tabla-scroll" role="region" aria-label="Clientes" tabIndex={0}>
          <table className="tabla">
            <thead>
              <tr>
                <th>Cliente</th>
                <th>NIT</th>
                <th>Proyectos activos</th>
                <th>Acciones</th>
              </tr>
            </thead>
            <tbody>
              {clientes.map((c) => (
                <tr key={c.id} className={c.archivado ? 'fila-inactiva' : undefined}>
                  <td>
                    {c.nombre}
                    {c.archivado && <span className="pill pill-gray"> Archivado</span>}
                  </td>
                  <td>{c.nit || '—'}</td>
                  <td>{c.proyectos_activos}</td>
                  <td>
                    <div className="fila-izq">
                      <button
                        type="button"
                        className="btn btn-sec"
                        onClick={() => setEditando({ tipo: 'cliente', ...c })}
                      >
                        Editar
                      </button>
                      <button
                        type="button"
                        className="btn btn-sec"
                        onClick={() => archivar('cliente', c)}
                        disabled={!c.archivado && c.proyectos_activos > 0}
                        title={
                          !c.archivado && c.proyectos_activos > 0 ? 'Archiva primero sus proyectos activos' : undefined
                        }
                      >
                        {c.archivado ? 'Reactivar' : 'Archivar'}
                      </button>
                      <button
                        type="button"
                        className="btn btn-sec txt-bad"
                        onClick={() => eliminar('cliente', c)}
                        disabled={c.proyectos_activos > 0}
                        title={c.proyectos_activos > 0 ? 'Tiene proyectos: no se puede eliminar' : undefined}
                      >
                        Eliminar
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </form>
    </div>
  )
}
