import { useCallback, useEffect, useState } from 'react'
import { api } from '../api.js'
import { useApp } from '../contexto.jsx'
import { useAviso } from '../vivo/useAviso.js'
import FormEdicion from '../componentes/FormEdicion.jsx'
import Icono from '../componentes/Icono.jsx'
import { Campo, ListaBusqueda } from '../componentes/campos/index.js'
import Tabla from '../componentes/Tabla.jsx'
import { useEdicion } from '../componentes/useEdicion.js'

const COLUMNAS_CLIENTES = [
  ['Cliente', 'nombre'],
  ['NIT', 'corto'],
  ['Proyectos activos', 'corto'],
  ['Acciones', 'acciones'],
]

const COLUMNAS_PROYECTOS = [['Proyecto', 'nombre'], ['Número', 'corto'], ['Cliente'], ['Acciones', 'acciones']]

// Proyectos y clientes (#65, D21): la líder y el administrador los crean, editan y archivan aquí.
// Nada con historial se borra: se archiva y deja de salir en las listas. La API vuelve a revisarlo todo.
const PROY_VACIO = { nombre: '', codigo: '', cliente: null }
const CLI_VACIO = { nombre: '', nit: '' }

const enPalabras = (tipo, x) =>
  tipo === 'proyecto'
    ? `nombre «${x.nombre}», número «${x.codigo || 'sin número'}» y cliente «${x.cliente_nombre}»`
    : `nombre «${x.nombre}» y NIT «${x.nit || 'sin NIT'}»`

export default function Proyectos() {
  const { avisar, cargarMaestros } = useApp()
  const [clientes, setClientes] = useState([])
  const [proyectos, setProyectos] = useState([])
  const [q, setQ] = useState('')
  const [verArchivados, setVerArchivados] = useState(false)
  const [nuevo, setNuevo] = useState(PROY_VACIO)
  const [nuevoCli, setNuevoCli] = useState(CLI_VACIO)
  const edicion = useEdicion() // uno a la vez, sea proyecto o cliente (AUD-123)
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

  // El error de «Nuevo proyecto» habla de lo que había: al corregir un campo o hacer otra cosa bien, se quita (#338)
  function escribir(parcial) {
    setNuevo((n) => ({ ...n, ...parcial }))
    setError('')
  }

  async function refrescar() {
    await Promise.all([cargarClientes(), cargarProyectos()])
    cargarMaestros() // la copia del celular para elegir proyecto sin señal
  }

  async function ejecutar(promesa, mensaje) {
    try {
      await promesa
      await refrescar()
      setError('')
      avisar(mensaje)
      return true
    } catch (err) {
      avisar(err.message, 'error')
      if (err.codigo === 'version') {
        await refrescar() // alguien más lo cambió: se recarga lo último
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

  // Se manda la versión que se estaba viendo: si otra persona lo cambió, el servidor responde 409 (AUD-07). Se recarga
  // lo último, se dice qué quedó y no se pierde lo escrito: la persona decide si lo guarda encima.
  async function guardarEdicion({ tipo, id, datos, version }) {
    try {
      await api.patch(`/${tipo}s/${id}/`, { ...datos, version })
    } catch (err) {
      if (err.codigo !== 'version') throw err
      await refrescar()
      const hoy = await api.get(`/${tipo}s/${id}/`)
      edicion.ponerVersion(hoy.version)
      throw new Error(
        `Otra persona cambió este ${tipo} mientras lo editabas. Ahora dice: ${enPalabras(tipo, hoy)}. ` +
          'Lo que escribiste sigue aquí: revísalo y toca «Guardar» para dejarlo así, o «Cancelar» para no cambiar nada.',
        { cause: err },
      )
    }
    await refrescar()
    setError('')
    avisar('Cambios guardados.')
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

  const { abierta, cambiar } = edicion
  const editarProyecto = (fuera) => (
    <tr key="editar" className="fila-edicion">
      <td colSpan={COLUMNAS_PROYECTOS.length}>
        <FormEdicion
          edicion={edicion}
          titulo={`Editar proyecto: ${abierta.nombre}`}
          listo={Boolean(abierta.datos.nombre.trim() && abierta.datos.cliente)}
          fuera={fuera}
          onGuardar={guardarEdicion}
        >
          <Campo etiqueta="Nombre" requerido>
            {(a) => <input {...a} value={abierta.datos.nombre} onChange={(e) => cambiar({ nombre: e.target.value })} />}
          </Campo>
          <Campo etiqueta="Número del proyecto" ayuda="Opcional. No se repite entre proyectos.">
            {(a) => <input {...a} value={abierta.datos.codigo} onChange={(e) => cambiar({ codigo: e.target.value })} />}
          </Campo>
          <ListaBusqueda
            etiqueta="Cliente"
            requerido
            minLetras={1}
            opciones={opcionesCliente}
            valor={abierta.datos.cliente}
            etiquetaActual={abierta.fila.cliente_nombre}
            onCambio={(v) => cambiar({ cliente: v })}
          />
        </FormEdicion>
      </td>
    </tr>
  )
  const editarCliente = (fuera) => (
    <tr key="editar" className="fila-edicion">
      <td colSpan={COLUMNAS_CLIENTES.length}>
        <FormEdicion
          edicion={edicion}
          titulo={`Editar cliente: ${abierta.nombre}`}
          listo={Boolean(abierta.datos.nombre.trim())}
          fuera={fuera}
          onGuardar={guardarEdicion}
        >
          <Campo etiqueta="Nombre" requerido>
            {(a) => <input {...a} value={abierta.datos.nombre} onChange={(e) => cambiar({ nombre: e.target.value })} />}
          </Campo>
          <Campo etiqueta="NIT">
            {(a) => <input {...a} value={abierta.datos.nit} onChange={(e) => cambiar({ nit: e.target.value })} />}
          </Campo>
        </FormEdicion>
      </td>
    </tr>
  )
  const claseFila = (tipo, x) =>
    [x.archivado && 'fila-inactiva', edicion.es(tipo, x.id) && 'fila-activa'].filter(Boolean).join(' ') || undefined

  return (
    <div className="stack letra-16" ref={edicion.raiz}>
      <form className="card stack" onSubmit={crearProyecto}>
        <h2>Nuevo proyecto</h2>
        <div className="grid2">
          <Campo etiqueta="Nombre del proyecto" requerido>
            {(a) => <input {...a} value={nuevo.nombre} onChange={(e) => escribir({ nombre: e.target.value })} />}
          </Campo>
          <Campo etiqueta="Número del proyecto" ayuda="Opcional. No se repite entre proyectos.">
            {(a) => <input {...a} value={nuevo.codigo} onChange={(e) => escribir({ codigo: e.target.value })} />}
          </Campo>
          <ListaBusqueda
            etiqueta="Cliente"
            requerido
            minLetras={1}
            opciones={opcionesCliente}
            valor={nuevo.cliente}
            onCambio={(v) => escribir({ cliente: v })}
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
          <label className="crece">
            Buscar proyecto
            <input
              type="search"
              placeholder="Nombre, número o cliente"
              value={q}
              onChange={(e) => setQ(e.target.value)}
            />
          </label>
          <label className="check">
            <input type="checkbox" checked={verArchivados} onChange={(e) => setVerArchivados(e.target.checked)} />
            Ver archivados
          </label>
        </div>
        <Tabla etiqueta="Proyectos" columnas={COLUMNAS_PROYECTOS}>
          {edicion.conFormulario(
            'proyecto',
            proyectos,
            (p) => (
              <tr key={p.id} className={claseFila('proyecto', p)}>
                <td>
                  {p.nombre}
                  {p.archivado && <span className="pill pill-gray"> Archivado</span>}
                </td>
                <td>
                  <span className="sin-corte">{p.codigo || '—'}</span>
                </td>
                <td>{p.cliente_nombre}</td>
                <td>
                  <div className="fila-izq">
                    <button
                      type="button"
                      className="btn btn-sec"
                      {...edicion.boton('proyecto', p.id)}
                      onClick={() =>
                        edicion.abrir('proyecto', p, p.nombre, {
                          nombre: p.nombre,
                          codigo: p.codigo,
                          cliente: p.cliente,
                        })
                      }
                    >
                      Editar
                    </button>
                    <button
                      type="button"
                      className="btn btn-sec"
                      onClick={() => archivar('proyecto', p)}
                      disabled={edicion.es('proyecto', p.id)}
                    >
                      {p.archivado ? 'Reactivar' : 'Archivar'}
                    </button>
                    <button
                      type="button"
                      className="btn btn-sec txt-bad"
                      onClick={() => eliminar('proyecto', p)}
                      disabled={edicion.es('proyecto', p.id)}
                    >
                      Eliminar
                    </button>
                  </div>
                </td>
              </tr>
            ),
            editarProyecto,
          )}
          {!proyectos.length && (
            <tr>
              <td colSpan={4} className="muted">
                {verArchivados ? 'No hay proyectos archivados.' : 'No hay proyectos que coincidan.'}
              </td>
            </tr>
          )}
        </Tabla>
      </section>

      {/* La tabla va fuera del formulario de crear: el de editar se abre dentro de ella (AUD-123) */}
      <section className="card stack">
        <h2>Clientes</h2>
        <form className="stack" onSubmit={crearCliente}>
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
                <input
                  {...a}
                  value={nuevoCli.nit}
                  onChange={(e) => setNuevoCli({ ...nuevoCli, nit: e.target.value })}
                />
              )}
            </Campo>
          </div>
          <div>
            <button className="btn btn-pri" disabled={!nuevoCli.nombre.trim()}>
              <Icono n="mas" size={18} /> Crear cliente
            </button>
          </div>
        </form>
        <Tabla etiqueta="Clientes" columnas={COLUMNAS_CLIENTES}>
          {edicion.conFormulario(
            'cliente',
            clientes,
            (c) => (
              <tr key={c.id} className={claseFila('cliente', c)}>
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
                      {...edicion.boton('cliente', c.id)}
                      onClick={() => edicion.abrir('cliente', c, c.nombre, { nombre: c.nombre, nit: c.nit })}
                    >
                      Editar
                    </button>
                    <button
                      type="button"
                      className="btn btn-sec"
                      onClick={() => archivar('cliente', c)}
                      disabled={edicion.es('cliente', c.id) || (!c.archivado && c.proyectos_activos > 0)}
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
                      disabled={edicion.es('cliente', c.id) || c.proyectos_activos > 0}
                      title={c.proyectos_activos > 0 ? 'Tiene proyectos: no se puede eliminar' : undefined}
                    >
                      Eliminar
                    </button>
                  </div>
                </td>
              </tr>
            ),
            editarCliente,
          )}
        </Tabla>
      </section>
    </div>
  )
}
