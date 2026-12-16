import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import Icono from '../componentes/Icono.jsx'
import { useApp } from '../contexto.jsx'
import { accionEnviar, accionGuardar } from '../solicitudes/acciones.js'
import Elementos from '../solicitudes/Elementos.jsx'
import InfoGeneral from '../solicitudes/InfoGeneral.jsx'
import InfoOperativa from '../solicitudes/InfoOperativa.jsx'
import { borrarEnCurso, faltantes, guardarEnCurso, leerEnCurso, solicitudVacia } from '../solicitudes/formulario.js'
import { fmtFecha } from '../util.js'

// Solicitud en elaboración o devuelta (§6): información general (#28), elementos (#29), información operativa
// (#30), guardar borrador y enviar a la líder (#31). Funciona sin señal: lo escrito vive en el celular y lo que se
// guarda o envía sin señal queda en la cola, con su número "Provisional" hasta que llegue al servidor (D11).
export default function NuevaSolicitud() {
  const { user, maestros, online, ejecutarAccion, avisar } = useApp()
  const nav = useNavigate()
  const [form, setForm] = useState(null)
  const [ocupado, setOcupado] = useState(false)
  const [error, setError] = useState('')
  const cargada = useRef(false)

  // Retoma lo que estaba llenando en este celular (si cerró la app o se fue la señal)
  useEffect(() => {
    let vivo = true
    leerEnCurso(user.id).then((guardado) => {
      if (!vivo) return
      // Lo guardado por una versión anterior de la pantalla puede no traer las secciones nuevas
      setForm(guardado ? { ...solicitudVacia(), ...guardado } : solicitudVacia())
      cargada.current = true
    })
    return () => {
      vivo = false
    }
  }, [user.id])

  const cambiar = useCallback((parcial) => setForm((f) => ({ ...f, ...parcial, sinGuardar: true })), [])

  useEffect(() => {
    if (form && cargada.current) guardarEnCurso(user.id, form)
  }, [form, user.id])

  // Guarda (crea o edita) y devuelve el formulario con la versión nueva. null si el servidor lo rechazó
  async function guardar(f) {
    const { accion, version } = accionGuardar(f, user.id)
    const r = await ejecutarAccion(accion)
    if (r.datos) return { ...f, ...datosServidor(r.datos), sinGuardar: false }
    return { ...f, version, sinGuardar: false } // en la cola: la versión que tendrá al llegar
  }

  async function alGuardar() {
    setOcupado(true)
    setError('')
    try {
      const f = await guardar(form)
      setForm(f)
      avisar(
        f.numero
          ? `Borrador ${f.numero} guardado.`
          : online
            ? 'Borrador guardado.'
            : 'Sin señal: el borrador quedó en Pendientes y se guarda al volver la señal.',
      )
    } catch (e) {
      setError(e.message)
    } finally {
      setOcupado(false)
    }
  }

  async function alEnviar() {
    const falta = faltantes(form)
    if (falta.length) return setError(`Para enviar falta ${falta.join(', ')}.`)
    setOcupado(true)
    setError('')
    try {
      let f = form
      if (f.sinGuardar || f.version == null) {
        f = await guardar(f)
        setForm(f)
      }
      const { accion } = accionEnviar(f, user.id)
      const r = await ejecutarAccion(accion)
      cargada.current = false // lo que quede en pantalla ya no se vuelve a guardar en el celular
      await borrarEnCurso(user.id)
      avisar(
        r.datos
          ? `Solicitud ${r.datos.numero} enviada a la líder de servicios.`
          : 'Sin señal: la solicitud quedó Provisional en Pendientes. Recibe su número al enviarse.',
      )
      nav('/solicitudes')
    } catch (e) {
      // El servidor la rechazó (por ejemplo, un elemento archivado): se queda en pantalla para corregir
      setError(e.message)
      if (e.codigo === 'version') setError(`${e.message} Abre la solicitud de nuevo desde Mis solicitudes.`)
    } finally {
      setOcupado(false)
    }
  }

  async function alDescartar() {
    if (!window.confirm('¿Descartar lo que no has guardado? Lo ya guardado en el servidor se conserva.')) return
    cargada.current = false
    await borrarEnCurso(user.id)
    nav('/solicitudes')
  }

  if (!form) return <p className="muted">Cargando…</p>
  const devuelta = form.estado === 'DEVUELTA'
  const ultimaDevolucion = form.devoluciones.at(-1)
  return (
    <div className="stack">
      <div className="cab-pagina">
        <h1>{form.version == null ? 'Nueva solicitud' : `Solicitud ${form.numero || 'Provisional'}`}</h1>
        <p className="muted">
          {form.numero ? form.numero : `Provisional · ${form.id.slice(0, 6)}`}
          {devuelta ? ' · Devuelta para corrección' : form.version != null ? ' · Borrador' : ''}
          {form.sinGuardar ? ' · Cambios sin guardar (se conservan en este celular)' : ''}
        </p>
      </div>
      {devuelta && ultimaDevolucion && (
        <p className="msg-error" role="status">
          <Icono n="alerta" size={18} />
          {ultimaDevolucion.por_nombre} la devolvió el {fmtFecha(ultimaDevolucion.fecha)}: «
          {ultimaDevolucion.comentario}»
        </p>
      )}
      <InfoGeneral
        form={form}
        cambiar={cambiar}
        proyectos={maestros.proyectos || []}
        solicitante={user.nombre || user.username}
        online={online}
      />
      <Elementos form={form} cambiar={cambiar} catalogo={maestros.catalogo || []} />
      <InfoOperativa form={form} cambiar={cambiar} />
      {error && (
        <p className="msg-error" role="alert">
          <Icono n="alerta" size={18} />
          {error}
        </p>
      )}
      <div className="fila-izq barra-acciones">
        <button type="button" className="btn btn-pri" onClick={alEnviar} disabled={ocupado}>
          {devuelta ? 'Reenviar a revisión' : 'Enviar a revisión'}
        </button>
        <button type="button" className="btn btn-sec" onClick={alGuardar} disabled={ocupado}>
          Guardar borrador
        </button>
        <button type="button" className="btn btn-sec txt-bad" onClick={alDescartar} disabled={ocupado}>
          Descartar
        </button>
      </div>
      {!online && (
        <p className="ayuda">Sin señal: guardar y enviar quedan en Pendientes y se mandan solos al volver la señal.</p>
      )}
    </div>
  )
}

// De la respuesta del servidor solo se toma lo que él decide: versión, número y estado
function datosServidor(s) {
  return { version: s.version, numero: s.numero, estado: s.estado, devoluciones: s.devoluciones || [] }
}
