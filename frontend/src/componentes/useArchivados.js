import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { useAviso } from '../vivo/useAviso.js'

const NADA = { proyectos: [], clientes: [] }

// AUD-138: los proyectos y clientes archivados, para buscar lo de una obra terminada. Se piden al abrir la pantalla y no
// van en la copia del celular: en «Nueva solicitud» siguen sin salir. Sin respuesta, quedan solo los vigentes
export function useArchivados(pedir = true) {
  const [archivados, setArchivados] = useState(NADA)
  const [vez, setVez] = useState(0)
  useAviso(['proyectos.cambio'], () => setVez((n) => n + 1))
  useEffect(() => {
    if (!pedir) return
    let vivo = true
    Promise.all(['proyectos', 'clientes'].map((x) => api.get(`/${x}/?archivado=1`)))
      .then(([proyectos, clientes]) => vivo && setArchivados({ proyectos, clientes }))
      .catch(() => null)
    return () => {
      vivo = false
    }
  }, [pedir, vez])
  return archivados
}
