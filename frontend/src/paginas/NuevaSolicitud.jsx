import { useCallback, useEffect, useRef, useState } from 'react'
import { useApp } from '../contexto.jsx'
import Elementos from '../solicitudes/Elementos.jsx'
import InfoGeneral from '../solicitudes/InfoGeneral.jsx'
import InfoOperativa from '../solicitudes/InfoOperativa.jsx'
import { guardarEnCurso, leerEnCurso, solicitudVacia } from '../solicitudes/formulario.js'

// Nueva solicitud (§6): información general (#28), elementos (#29), información operativa (#30).
// Guardar o enviar llega con #31. Funciona sin señal con la copia local de proyectos.
export default function NuevaSolicitud() {
  const { user, maestros, online } = useApp()
  const [form, setForm] = useState(null)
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

  const cambiar = useCallback((parcial) => setForm((f) => ({ ...f, ...parcial })), [])

  useEffect(() => {
    if (form && cargada.current) guardarEnCurso(user.id, form)
  }, [form, user.id])

  if (!form) return <p className="muted">Cargando…</p>
  return (
    <div className="stack">
      <div className="cab-pagina">
        <h1>Nueva solicitud</h1>
        <p className="muted">
          Provisional · {form.id.slice(0, 6)}. Lo que escribes se guarda en este celular mientras la llenas.
        </p>
      </div>
      <InfoGeneral
        form={form}
        cambiar={cambiar}
        proyectos={maestros.proyectos || []}
        solicitante={user.nombre || user.username}
        online={online}
      />
      <Elementos form={form} cambiar={cambiar} catalogo={maestros.catalogo || []} />
      <InfoOperativa form={form} cambiar={cambiar} />
    </div>
  )
}
