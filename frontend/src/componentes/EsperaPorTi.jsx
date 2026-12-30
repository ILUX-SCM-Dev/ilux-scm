import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, usarCopiaLocal } from '../api.js'
import { useConsultaVigente } from '../consultaVigente.js'
import { useApp } from '../contexto.jsx'
import { formatearEntero } from '../formato.js'
import { leerLista } from '../solicitudes/lista.js'
import { CADA_LISTA, useAviso } from '../vivo/useAviso.js'

// Lo que espera por cada perfil. `consulta` es lo que se cuenta y `ruta`, la lista con ese mismo filtro: la cifra y el
// total de la lista salen de la misma consulta de la API. `estado`: para contar sin señal con la copia del celular.
// `de`: dónde se cuenta, si no son solicitudes
const REMISIONES = '/despachos/?generadas=1&'
const CIFRAS = [
  {
    accion: 'solicitud.revisar',
    texto: 'Solicitudes por atender',
    consulta: 'estado=EN_REVISION,PENDIENTE_APROBACION_CLIENTE,PENDIENTE_AUTORIZACION',
    ruta: '/panel-solicitudes',
  },
  {
    accion: 'solicitud.crear',
    texto: 'Devueltas para corregir',
    consulta: 'mias=1&estado=DEVUELTA',
    ruta: '/solicitudes?estado=DEVUELTA',
    estado: 'DEVUELTA',
  },
  {
    accion: 'solicitud.crear',
    texto: 'Borradores',
    consulta: 'mias=1&estado=EN_ELABORACION',
    ruta: '/solicitudes?estado=EN_ELABORACION',
    estado: 'EN_ELABORACION',
  },
  // AUD-134: al generar la última remisión, la solicitud sale de la Bandeja aunque la remisión siga sin salir
  {
    accion: 'remision.preparar',
    texto: 'Remisiones por despachar',
    de: REMISIONES,
    consulta: 'estado=GENERADA',
    ruta: '/remisiones?estado=GENERADA',
  },
  {
    accion: 'remision.preparar',
    texto: 'No llegaron a la obra',
    de: REMISIONES,
    consulta: 'estado=PENDIENTE_ENTREGA',
    ruta: '/remisiones?estado=PENDIENTE_ENTREGA',
  },
]

// AUD-105: encima de los accesos de Inicio y de la Bandeja. Cada cifra abre la lista ya filtrada
export default function EsperaPorTi() {
  const { user, puede, online, cola } = useApp()
  const [cifras, setCifras] = useState({})
  const [deCopia, setDeCopia] = useState(false)
  const turnos = useConsultaVigente()
  const mias = CIFRAS.filter((c) => puede(c.accion))
  const claves = mias.map((c) => c.texto).join()

  const contar = useCallback(async () => {
    const turno = turnos.nueva()
    let copia = null
    const pares = await Promise.all(
      CIFRAS.filter((c) => claves.split(',').includes(c.texto)).map(async (c) => {
        try {
          return [c.texto, (await api.get((c.de ?? '/solicitudes/?') + c.consulta)).count]
        } catch (e) {
          if (!c.estado || !usarCopiaLocal(e)) return [c.texto, null]
          copia ??= leerLista(user.id)
          return [c.texto, (await copia).filter((s) => s.estado === c.estado).length]
        }
      }),
    )
    if (!turnos.vigente(turno)) return
    setCifras(Object.fromEntries(pares))
    setDeCopia(copia !== null)
  }, [claves, user.id, turnos])

  useEffect(() => {
    if (claves) contar()
  }, [contar, claves, online])
  useAviso(['solicitud.', 'remision.'], () => claves && contar(), CADA_LISTA)

  if (!mias.length) return null
  const filas = mias.map((c) => [c.texto, c.ruta, cifras[c.texto]])
  if (puede('solicitud.crear')) filas.push(['Pendientes de enviar', '/pendientes', cola.length])
  return (
    <section className="stack-sm" aria-labelledby="espera-titulo">
      <h2 id="espera-titulo">Lo que espera por ti</h2>
      <ul className="cifras">
        {filas.map(([texto, ruta, n]) => (
          <li key={ruta}>
            <Link to={ruta} className={'cifra' + (n > 0 ? ' cifra-hay' : '')}>
              <strong>{n == null ? '—' : formatearEntero(n)}</strong> <span>{texto}</span>
            </Link>
          </li>
        ))}
      </ul>
      {deCopia && <p className="ayuda">Sin respuesta del servidor: se cuenta lo descargado en este celular.</p>}
    </section>
  )
}
