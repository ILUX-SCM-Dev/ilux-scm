import { useEffect, useImperativeHandle, useRef, useState } from 'react'
import { CampoDecimal, CampoEntero, ListaBusqueda } from '../componentes/campos/index.js'
import Icono from '../componentes/Icono.jsx'
import Scanner from '../componentes/Scanner.jsx'
import { formatearDecimal } from '../formato.js'
import { nombrador, unidadEnTexto } from '../nombres.js'
import { etiquetaUnidad, TIPOS } from '../util.js'
import { opcionesMaterial } from './formulario.js'
import Tabla from '../componentes/Tabla.jsx'

const COLUMNAS = [
  ['#', 'oculto'],
  ['Código', 'corto'],
  ['Elemento', 'nombre'],
  ['Unidad', 'unidad'],
  ['Cantidad', 'cantidad'],
  ['Acciones', 'acciones'],
]

// Lo máximo que guarda la base (12 dígitos, 2 decimales)
const CANTIDAD_MAXIMA = 9999999999.99

// §6.2 Elementos solicitados (#29, D17). Busca en la copia local del catálogo (sirve sin señal) y arma la lista
// Código · Elemento · Unidad · Cantidad. Decimales solo en las unidades que los admiten (las define la empresa, #63).
// Almacén lo usa también para preparar el despacho (#40): otro título y el escáner de códigos para agregar.
// AUD-127: lo que se eligió y no se agregó (o la fila que se está cambiando) vive aquí. Antes de enviar, guardar o
// generar, la pantalla llama `control.current.revisar()`: si hay algo a medias lo dice, lleva el cursor y devuelve true.
// `onAMedias` recibe ese mismo texto ('' si no hay nada), para la pantalla que necesite explicar un botón.
export default function Elementos({
  form,
  cambiar,
  catalogo,
  titulo = 'Elementos solicitados',
  nombreTabla = 'Elementos de la solicitud',
  vacio = 'Todavía no hay elementos. Para enviar la solicitud hace falta al menos uno.',
  escaner = false,
  control,
  onAMedias,
}) {
  const [camara, setCamara] = useState(false)
  const [elegido, setElegido] = useState(null) // material del catálogo
  const [cantidad, setCantidad] = useState(null)
  const [editando, setEditando] = useState(null) // índice de la fila que se está editando
  const [error, setError] = useState('')
  const [cantidadValida, setCantidadValida] = useState(true) // lo escrito es un número (si no, no se agrega)

  const porId = new Map(catalogo.map((m) => [m.id, m]))
  const opciones = opcionesMaterial(catalogo)
  const material = elegido && porId.get(elegido)

  const fila = editando === null ? null : form.elementos[editando]
  const tocado = fila
    ? fila.material !== elegido || Number(fila.cantidad) !== cantidad || !cantidadValida
    : elegido !== null || cantidad !== null || !cantidadValida
  let aMedias = ''
  if (tocado && fila) aMedias = `Estás cambiando «${fila.nombre}» y falta guardarlo.`
  else if (tocado && elegido !== null)
    aMedias = `Elegiste «${material?.nombre ?? 'un elemento'}» y no lo has agregado a la lista.`
  else if (tocado) aMedias = 'Escribiste una cantidad y falta elegir el elemento.'
  const queHacer = fila
    ? 'Toca «Cambiar en la lista» o, si lo quieres dejar como estaba, «Cancelar».'
    : elegido !== null
      ? 'Toca «Agregar» o, si no lo necesitas, «Quitarlo».'
      : 'Búscalo o, si no lo necesitas, toca «Quitarlo».'
  const [avisado, setAvisado] = useState(false)
  const renglon = useRef(null)
  useImperativeHandle(control, () => ({
    revisar() {
      if (!aMedias) return false
      setError('')
      setAvisado(true)
      const donde = elegido === null ? '[role="combobox"]' : '.campo-numero'
      const campo = renglon.current?.querySelector(donde)
      campo?.focus({ preventScroll: true })
      // Arriba: debajo quedan a la vista el mensaje y sus botones, sin que los tape la barra del celular
      campo?.closest('.campo')?.scrollIntoView?.({ block: 'start' })
      return true
    },
  }))
  useEffect(() => {
    onAMedias?.(aMedias)
  }, [aMedias]) // eslint-disable-line react-hooks/exhaustive-deps

  function limpiar() {
    setElegido(null)
    setCantidad(null)
    setCantidadValida(true)
    setEditando(null)
    setError('')
    setAvisado(false)
  }

  function agregar() {
    setAvisado(false)
    if (!material) return setError('Elige un elemento de la lista.')
    // Auditoría 2: con un texto no válido (por ejemplo "1,234") el campo guarda el último número válido; no se
    // agrega ese valor viejo sin avisar
    const soloEnteros = `Escribe un número entero, sin decimales: este elemento se cuenta en ${unidadEnTexto(material.unidad, 2)}.`
    if (!cantidadValida)
      return setError(
        material.admite_decimales ? 'La cantidad escrita no es válida: máximo 2 decimales, con coma.' : soloEnteros,
      )
    if (!cantidad || cantidad <= 0) return setError('Escribe una cantidad mayor que cero.')
    if (cantidad > CANTIDAD_MAXIMA) return setError('La cantidad es demasiado grande.')
    if (!material.admite_decimales && !Number.isInteger(cantidad)) return setError(soloEnteros)
    const repetido = form.elementos.findIndex((e, i) => e.material === material.id && i !== editando)
    if (repetido >= 0)
      return setError(
        `«${material.nombre}» ya está en la lista, en la fila ${repetido + 1}. Toca «Editar» en esa fila.`,
      )
    const fila = {
      material: material.id,
      codigo: material.codigo,
      nombre: material.nombre,
      unidad: material.unidad,
      admite_decimales: material.admite_decimales,
      cantidad,
      // Al editar una fila se conserva su observación
      ...(editando !== null && form.elementos[editando]?.observacion
        ? { observacion: form.elementos[editando].observacion }
        : {}),
    }
    const lista = [...form.elementos]
    if (editando === null) lista.push(fila)
    else lista[editando] = fila
    cambiar({ elementos: lista })
    limpiar()
  }

  function editar(i) {
    const e = form.elementos[i]
    setCantidadValida(true)
    setEditando(i)
    setElegido(e.material)
    setCantidad(e.cantidad)
    setError('')
    setAvisado(false)
  }

  function eliminar(i) {
    cambiar({ elementos: form.elementos.filter((_, j) => j !== i) })
    if (editando !== null) limpiar()
  }

  // Un código leído con la cámara o con un lector USB/Bluetooth elige el elemento; la cantidad se escribe
  function codigoLeido(texto) {
    const codigo = String(texto).trim().toLowerCase()
    const m = catalogo.find((x) => String(x.codigo).toLowerCase() === codigo)
    if (!m) return setError(`El código ${texto} no está en el catálogo.`)
    setEditando(null)
    setElegido(m.id)
    setCantidad(null)
    setCantidadValida(true)
    setError('')
    setAvisado(false)
  }

  const nombre = nombrador(form.elementos)
  const CampoCantidad = material && !material.admite_decimales ? CampoEntero : CampoDecimal

  return (
    <section className="card stack" aria-labelledby="sec-elementos">
      <h2 id="sec-elementos">{titulo}</h2>
      {!catalogo.length && (
        <p className="msg-error">
          <Icono n="alerta" size={18} />
          No hay catálogo en este celular. Ábrelo una vez con señal para descargarlo.
        </p>
      )}
      <div className="grid-elemento" ref={renglon}>
        <ListaBusqueda
          etiqueta={editando === null ? 'Buscar elemento' : `Editar fila ${editando + 1}`}
          opciones={opciones}
          valor={elegido}
          etiquetaActual={editando !== null ? form.elementos[editando]?.nombre : undefined}
          onCambio={(v) => {
            setElegido(v)
            setError('')
          }}
          placeholder="Nombre o código…"
          ayuda="¿No existe? La líder de servicios o el administrador lo crea en Gestión › Catálogo."
        />
        <div className="campo">
          <span className="campo-etiqueta">Unidad</span>
          <p className="dato-fijo" data-testid="unidad">
            {material ? etiquetaUnidad(material.unidad) : '—'}
          </p>
        </div>
        <CampoCantidad
          key={`${elegido}-${editando}`}
          etiqueta="Cantidad"
          valor={cantidad}
          onCambio={setCantidad}
          onValidez={setCantidadValida}
          min={material && !material.admite_decimales ? 1 : undefined}
          max={CANTIDAD_MAXIMA}
          ayuda={material ? (material.admite_decimales ? 'Admite decimales (con coma).' : 'Solo enteros.') : undefined}
        />
      </div>
      {error && (
        <p className="msg-error" role="alert">
          <Icono n="alerta" size={18} />
          {error}
        </p>
      )}
      {avisado && aMedias && !error && (
        <p className="msg-error" role="alert">
          <Icono n="alerta" size={18} />
          {aMedias} {queHacer}
        </p>
      )}
      <div className="fila-izq">
        <button type="button" className="btn btn-pri" onClick={agregar} disabled={!material}>
          <Icono n="mas" size={18} /> {editando === null ? 'Agregar' : 'Cambiar en la lista'}
        </button>
        {escaner && (
          <button type="button" className="btn btn-sec" onClick={() => setCamara((c) => !c)}>
            <Icono n="camara" size={18} /> {camara ? 'Cerrar cámara' : 'Escanear código'}
          </button>
        )}
        {editando !== null && (
          <button type="button" className="btn btn-sec" onClick={limpiar}>
            Cancelar
          </button>
        )}
        {avisado && tocado && editando === null && (
          <button type="button" className="btn btn-sec" onClick={limpiar}>
            Quitarlo
          </button>
        )}
      </div>

      {camara && <Scanner onCodigo={codigoLeido} onCerrar={() => setCamara(false)} />}

      {form.elementos.length > 0 ? (
        <Tabla etiqueta={nombreTabla} columnas={COLUMNAS}>
          {form.elementos.map((e, i) => {
            // Se archivó en el catálogo desde que se agregó: el servidor no la dejará enviar así
            const archivado = catalogo.length > 0 && !porId.has(e.material)
            const tipo = porId.get(e.material)?.tipo
            return (
              <tr key={`${e.material}-${i}`} className={editando === i ? 'fila-activa' : undefined}>
                <td>{i + 1}</td>
                <td>{e.codigo}</td>
                <td>
                  {e.nombre}
                  {tipo && tipo !== 'MATERIAL' && <span className="pill pill-gray"> {TIPOS[tipo]}</span>}
                  {archivado && <span className="pill pill-bad"> Ya no está en el catálogo</span>}
                </td>
                <td>{etiquetaUnidad(e.unidad)}</td>
                <td>{formatearDecimal(e.cantidad)}</td>
                <td>
                  <div className="fila-izq">
                    <button
                      type="button"
                      className="btn btn-sec"
                      aria-label={`Editar ${nombre(e)}`}
                      onClick={() => editar(i)}
                    >
                      Editar
                    </button>
                    <button
                      type="button"
                      className="btn btn-sec txt-bad"
                      aria-label={`Eliminar ${nombre(e)}`}
                      onClick={() => eliminar(i)}
                    >
                      Eliminar
                    </button>
                  </div>
                </td>
              </tr>
            )
          })}
        </Tabla>
      ) : (
        <p className="muted">{vacio}</p>
      )}
    </section>
  )
}
