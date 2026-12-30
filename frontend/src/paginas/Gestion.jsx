import { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { paginaSiguiente, useALaVista } from '../vivo/paginas.js'
import { CADA_LISTA, useAviso } from '../vivo/useAviso.js'
import { useConsultaVigente } from '../consultaVigente.js'
import { api } from '../api.js'
import { useApp } from '../contexto.jsx'
import { plural } from '../formato.js'
import { TIPOS } from '../util.js'
import { ConfigEmpresa, Unidades } from './ConfigEmpresa.jsx'
import Usuarios from './Usuarios.jsx'
import Proyectos from './Proyectos.jsx'
import FormEdicion from '../componentes/FormEdicion.jsx'
import Icono from '../componentes/Icono.jsx'
import { Campo } from '../componentes/campos/index.js'
import Pestanas from '../componentes/Pestanas.jsx'
import Tabla from '../componentes/Tabla.jsx'
import { useEdicion } from '../componentes/useEdicion.js'

const COLUMNAS_CATALOGO = [
  ['Código', 'corto'],
  ['Nombre', 'nombre'],
  ['Grupo', 'corto'],
  ['Unidad', 'corto'],
  ['Tipo'],
  ['Activo'],
  ['Acciones', 'acciones'],
]

const COLUMNAS_PROBLEMAS = [['Fila', 'corto'], ['Código', 'corto'], ['Problema']]

export default function Gestion() {
  const { puede } = useApp()
  const pestanas = [
    ['catalogo', 'Catálogo', 'catalogo.gestionar'],
    ['proyectos', 'Proyectos y clientes', 'proyectos.gestionar'],
    ['usuarios', 'Usuarios', 'usuarios.gestionar'],
    ['empresa', 'Empresa', 'configuracion.gestionar'],
    ['unidades', 'Unidades', 'configuracion.gestionar'],
  ].filter(([, , accion]) => puede(accion))
  // La pestaña va en la dirección: se puede enlazar (aviso de Inicio) y sobrevive a recargar
  const [params, setParams] = useSearchParams()
  const pedida = params.get('ver')
  const tab = pestanas.some(([k]) => k === pedida) ? pedida : pestanas[0]?.[0]
  const setTab = (k) => setParams({ ver: k }, { replace: true })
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
      <Pestanas lista={pestanas} activa={tab} onCambio={setTab} etiqueta="Qué gestionar" />
      {tab === 'catalogo' && <Catalogo />}
      {tab === 'usuarios' && <Usuarios />}
      {tab === 'empresa' && <ConfigEmpresa />}
      {tab === 'unidades' && <Unidades />}
      {tab === 'proyectos' && <Proyectos />}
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
          <Tabla etiqueta="Filas con problemas" columnas={COLUMNAS_PROBLEMAS}>
            {previa.errores.map((e) => (
              <tr key={e.fila}>
                <td>{e.fila}</td>
                <td>{e.codigo || '—'}</td>
                <td>{e.motivo}</td>
              </tr>
            ))}
          </Tabla>
        </>
      )}
      {previa.grupos_nuevos?.length > 0 && (
        <p className="msg-aviso">
          <Icono n="info" size={18} />
          <span>
            {previa.grupos_nuevos.length === 1 ? 'Se va a crear este grupo: ' : 'Se van a crear estos grupos: '}
            <strong>{previa.grupos_nuevos.join(', ')}</strong>. Si alguno está mal escrito, corrígelo en el archivo y
            revísalo de nuevo.
          </span>
        </p>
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
          Confirmo archivar {plural(r.a_archivar, 'elemento que no está', 'elementos que no están')} en el archivo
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

const ITEM_VACIO = { codigo: '', nombre: '', grupo_nombre: '', unidad: 'UNIDAD', tipo: '' } // el tipo se elige (AUD-137)

// Qué quedó después de tocar «Tipo» o «Activo» en la fila (AUD-137)
const comoQuedo = (m, campo) =>
  campo === 'tipo'
    ? `«${m.nombre}» quedó como ${TIPOS[m.tipo]}.`
    : m.activo
      ? `«${m.nombre}» quedó activo: ya se puede pedir.`
      : `«${m.nombre}» quedó inactivo: ya no se puede pedir. Los documentos ya hechos no cambian.`

function Catalogo() {
  const { avisar, cargarMaestros, maestros } = useApp()
  const [q, setQ] = useState('')
  const [tipo, setTipo] = useState('')
  const [datos, setDatos] = useState({ results: [], count: 0, next: null })
  const [nuevo, setNuevo] = useState(ITEM_VACIO)
  const edicion = useEdicion() // AUD-123
  const [archivo, setArchivo] = useState(null)
  const [desactivar, setDesactivar] = useState(false)
  const [resultado, setResultado] = useState('')
  const [previa, setPrevia] = useState(null) // análisis del archivo antes de aplicar (#67)
  const [ocupado, setOcupado] = useState(false)

  const consulta = useConsultaVigente()
  const vista = useALaVista(datos.results)
  // `enVivo`: algo cambió; se vuelve a pedir todo lo que ya estaba a la vista (AUD-139)
  const cargar = useCallback(
    async (enVivo = false) => {
      const p = new URLSearchParams({ todos: '1' })
      if (q) p.set('search', q)
      if (tipo) p.set('tipo', tipo)
      const turno = consulta.nueva()
      try {
        const r = await (enVivo ? vista.refrescar('/materiales/?' + p) : api.get('/materiales/?' + p))
        if (consulta.vigente(turno)) setDatos(r)
      } catch (e) {
        if (consulta.vigente(turno)) avisar(e.message, 'error')
      }
    },
    [q, tipo, avisar, consulta, vista],
  )
  async function mas() {
    const turno = consulta.actual()
    vista.pideMas()
    try {
      const r = await paginaSiguiente(datos.next)
      if (consulta.vigente(turno)) setDatos((d) => vista.sumar(d, r))
    } catch (e) {
      if (consulta.vigente(turno)) avisar(`No se pudieron traer más. ${e.message}`, 'error')
    }
  }
  useAviso(['catalogo.cambio'], () => cargar(true), CADA_LISTA) // otra persona cambió el catálogo (#66)
  useEffect(() => {
    const t = setTimeout(() => cargar(), 250)
    return () => clearTimeout(t)
  }, [cargar])

  async function cambiar(m, campo, valor) {
    try {
      const r = await api.patch(`/materiales/${m.id}/`, { [campo]: valor })
      setDatos((d) => ({ ...d, results: d.results.map((x) => (x.id === m.id ? r : x)) }))
      avisar(comoQuedo(r, campo))
      cargarMaestros()
    } catch (e) {
      avisar(e.message, 'error')
    }
  }

  // Solo va lo que cambió: así no se pisa lo que otra persona haya corregido en otro campo
  async function guardarEdicion({ id, datos, original }) {
    const cambios = Object.fromEntries(Object.entries(datos).filter(([k, v]) => v !== original[k]))
    if (!Object.keys(cambios).length) return
    const r = await api.patch(`/materiales/${id}/`, cambios)
    setDatos((d) => ({ ...d, results: d.results.map((x) => (x.id === id ? r : x)) }))
    avisar(`«${r.nombre}» quedó actualizado. Los documentos ya hechos no cambian.`)
    cargarMaestros()
  }

  async function crear(e) {
    e.preventDefault()
    try {
      const { grupo_nombre, ...resto } = nuevo
      // Sin grupo no se manda: la API lo deja en VARIOS, y vacío lo rechaza
      const r = await api.post('/materiales/', grupo_nombre.trim() ? nuevo : resto)
      avisar(`«${r.nombre}» quedó creado como ${TIPOS[r.tipo]}, en el grupo ${r.grupo}.`)
      setNuevo({ ...nuevo, codigo: '', nombre: '', tipo: '' })
      cargar(true)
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

  const { abierta, cambiar: escribir } = edicion
  const editarItem = (fuera) => (
    <tr key="editar" className="fila-edicion">
      <td colSpan={COLUMNAS_CATALOGO.length}>
        <FormEdicion
          edicion={edicion}
          titulo={`Editar ${abierta.fila.codigo}: ${abierta.nombre}`}
          listo={Boolean(abierta.datos.nombre.trim() && abierta.datos.grupo_nombre.trim())}
          fuera={fuera}
          onGuardar={guardarEdicion}
        >
          <p className="ayuda campo-ancho">
            El código no se cambia. Las solicitudes y remisiones ya hechas siguen como están.
          </p>
          <Campo etiqueta="Nombre" requerido className="campo-ancho">
            {(a) => (
              <input {...a} value={abierta.datos.nombre} onChange={(e) => escribir({ nombre: e.target.value })} />
            )}
          </Campo>
          <Campo etiqueta="Grupo" requerido>
            {(a) => (
              <input
                {...a}
                value={abierta.datos.grupo_nombre}
                onChange={(e) => escribir({ grupo_nombre: e.target.value })}
              />
            )}
          </Campo>
          <Campo etiqueta="Unidad" requerido>
            {(a) => (
              <select {...a} value={abierta.datos.unidad} onChange={(e) => escribir({ unidad: e.target.value })}>
                {!maestros.unidades.some((u) => u.codigo === abierta.fila.unidad) && (
                  <option value={abierta.fila.unidad}>{abierta.fila.unidad}</option> // la suya se desactivó
                )}
                {maestros.unidades.map((u) => (
                  <option key={u.codigo} value={u.codigo}>
                    {u.nombre} ({u.codigo})
                  </option>
                ))}
              </select>
            )}
          </Campo>
          <Campo etiqueta="Tipo" requerido>
            {(a) => (
              <select {...a} value={abierta.datos.tipo} onChange={(e) => escribir({ tipo: e.target.value })}>
                {Object.entries(TIPOS).map(([k, v]) => (
                  <option key={k} value={k}>
                    {v}
                  </option>
                ))}
              </select>
            )}
          </Campo>
        </FormEdicion>
      </td>
    </tr>
  )

  return (
    <div className="stack letra-16" ref={edicion.raiz}>
      <section className="card stack-sm">
        <h2>Importar catálogo (Excel o CSV)</h2>
        <p className="ayuda">
          Columnas: <code>codigo</code>, <code>nombre</code>, <code>grupo</code>, <code>unidad</code> y, opcional,{' '}
          <code>tipo</code> (MATERIAL, HERRAMIENTA o EQUIPO). También sirve el archivo del sistema contable. Primero se
          revisa sin cambiar nada; actualiza por código y nunca borra.
        </p>
        <form onSubmit={revisar} className="fila-form">
          <label className="btn btn-sec">
            <Icono n="excel" size={18} /> {archivo ? 'Cambiar archivo' : 'Elegir archivo'}
            <input
              type="file"
              className="oculto-visual"
              aria-label="Archivo del catálogo (Excel o CSV)"
              accept=".xls,.xlsx,.xlsm,.csv"
              onChange={(e) => {
                setArchivo(e.target.files[0] || null)
                setPrevia(null)
              }}
              data-testid="archivo"
            />
          </label>
          <span className="nombre-archivo">{archivo ? archivo.name : 'Ningún archivo elegido'}</span>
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
          <label className="campo-ancho">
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
            <select value={nuevo.tipo} onChange={(e) => setNuevo({ ...nuevo, tipo: e.target.value })} required>
              <option value="">Elige el tipo…</option>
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
          {plural(datos.count, 'ítem', 'ítems')}. El tipo dice si es material, herramienta o equipo.
        </p>
        <Tabla etiqueta="Catálogo de ítems" columnas={COLUMNAS_CATALOGO} tarjeta>
          {edicion.conFormulario(
            'item',
            datos.results,
            (m) => (
              <tr
                key={m.id}
                className={
                  [!m.activo && 'inactivo', edicion.es('item', m.id) && 'fila-activa'].filter(Boolean).join(' ') ||
                  undefined
                }
              >
                <td>{m.codigo}</td>
                <td>{m.nombre}</td>
                <td>{m.grupo}</td>
                <td>{m.unidad}</td>
                <td>
                  <select
                    value={m.tipo}
                    onChange={(e) => cambiar(m, 'tipo', e.target.value)}
                    aria-label={`Tipo de ${m.nombre}`}
                    disabled={edicion.es('item', m.id)}
                  >
                    {Object.entries(TIPOS).map(([k, v]) => (
                      <option key={k} value={k}>
                        {v}
                      </option>
                    ))}
                  </select>
                </td>
                <td>
                  <label className="check">
                    <input
                      type="checkbox"
                      checked={m.activo}
                      // Desmarcar = archivar: el elemento sigue en los documentos viejos, pero no se puede elegir
                      onChange={(e) => cambiar(m, 'activo', e.target.checked)}
                      aria-label={`Activo ${m.nombre}`}
                    />
                  </label>
                </td>
                <td>
                  <button
                    type="button"
                    className="btn btn-sec"
                    {...edicion.boton('item', m.id)}
                    onClick={() =>
                      edicion.abrir('item', m, m.nombre, {
                        nombre: m.nombre,
                        grupo_nombre: m.grupo,
                        unidad: m.unidad,
                        tipo: m.tipo,
                      })
                    }
                  >
                    Editar
                  </button>
                </td>
              </tr>
            ),
            editarItem,
          )}
        </Tabla>
        {datos.next && (
          <button type="button" className="btn btn-sec" onClick={mas}>
            Cargar más
          </button>
        )}
      </section>
    </div>
  )
}
