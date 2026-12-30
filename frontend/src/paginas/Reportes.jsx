import { useEffect, useRef, useState } from 'react'
import { api, descargar } from '../api.js'
import { CampoEntero, ListaBusqueda, numeroPorCorregir } from '../componentes/campos/index.js'
import Icono from '../componentes/Icono.jsx'
import OpcionesObra from '../componentes/OpcionesObra.jsx'
import { useArchivados } from '../componentes/useArchivados.js'
import { useApp } from '../contexto.jsx'
import { parametros } from './filtrosReporte.js'

// Excel consolidado (#53, §11.2): solicitudes y remisiones de un periodo con filtros. Se arma al pedirlo (D25) y
// requiere conexión (D11; la ruta va dentro de RequiereConexion). El permiso y las reglas están en el servidor.
const ESTADOS = [
  [
    'Solicitud',
    [
      ['EN_REVISION', 'En revisión'],
      ['DEVUELTA', 'Devuelta para corrección'],
      ['PENDIENTE_APROBACION_CLIENTE', 'Pendiente de aprobación del cliente'],
      ['PENDIENTE_AUTORIZACION', 'Pendiente de autorización'],
      ['AUTORIZADA', 'Autorizada para almacén'],
      ['EN_PROCESO_DESPACHO', 'En proceso de despacho'],
      ['REMISIONADA', 'Remisionada completamente'],
      ['CANCELADA', 'Cancelada'],
    ],
  ],
  [
    'Remisión',
    [
      ['GENERADA', 'Generada'],
      ['DESPACHADA', 'Despachada'],
      ['PENDIENTE_ENTREGA', 'Pendiente de entrega'],
      ['RECIBIDA', 'Recibida'],
      ['RECIBIDA_NOVEDADES', 'Recibida con novedades'],
      ['ANULADA', 'Anulada'],
    ],
  ],
]
const VACIO = {
  desde: '',
  hasta: '',
  proyecto: '',
  cliente: '',
  solicitante: '',
  receptor: '',
  conductor: '',
  servicio: '',
  estado: '',
}

export default function Reportes() {
  const { maestros } = useApp()
  const archivados = useArchivados()
  const pantalla = useRef(null)
  const [limpiezas, setLimpiezas] = useState(0) // un número mal escrito no está en `f`: se borra volviendo a montar su campo
  const [f, setF] = useState(VACIO)
  const [materiales, setMateriales] = useState([])
  const [personas, setPersonas] = useState({ solicitantes: [], receptores: [] })
  const [bajando, setBajando] = useState(false)
  const [error, setError] = useState('')
  const [acotado, setAcotado] = useState(false)
  useEffect(() => {
    api
      .get('/reportes/personas/')
      .then(setPersonas)
      .catch(() => {}) // sin la lista, esos dos filtros quedan en "Todos"
  }, [])
  const set = (k) => (e) => setF((x) => ({ ...x, [k]: e.target.value }))
  const opcionesMaterial = (maestros.catalogo || [])
    .filter((m) => !materiales.some((x) => x.id === m.id))
    .map((m) => ({ valor: m.id, etiqueta: `${m.codigo} · ${m.nombre}` }))

  async function bajar() {
    setAcotado(false)
    const malo = numeroPorCorregir(pantalla.current) // si no, el Excel saldría sin ese filtro y sin avisar
    setError(malo)
    if (malo) return
    setBajando(true)
    try {
      const r = await descargar('/reportes/consolidado/' + parametros(f, materiales), 'SCM_consolidado.xlsx')
      setAcotado(!!r?.acotado)
    } catch (e) {
      setError(e.message)
    } finally {
      setBajando(false)
    }
  }

  const obra = (etiqueta, k, cuales) => (
    <label>
      {etiqueta}
      <select value={f[k]} onChange={set(k)}>
        <OpcionesObra vigentes={maestros[cuales]} archivados={archivados[cuales]} />
      </select>
    </label>
  )
  const lista = (etiqueta, k, opciones) => (
    <label>
      {etiqueta}
      <select value={f[k]} onChange={set(k)}>
        <option value="">Todos</option>
        {opciones.map((o) => (
          <option key={o.id} value={o.id}>
            {o.nombre}
          </option>
        ))}
      </select>
    </label>
  )

  return (
    <div className="stack" ref={pantalla}>
      <div className="cab-pagina">
        <h1>Reportes</h1>
        <p className="muted">
          Excel consolidado de solicitudes y remisiones. Las solicitudes cuentan por su fecha de creación y las
          remisiones por su fecha de generación. Deja un filtro vacío para no usarlo.
        </p>
      </div>
      <section className="card stack" aria-labelledby="filtros-titulo">
        <h2 id="filtros-titulo">Filtros</h2>
        <div className="grid2">
          <label>
            Desde
            <input type="date" value={f.desde} onChange={set('desde')} />
          </label>
          <label>
            Hasta
            <input type="date" value={f.hasta} onChange={set('hasta')} />
          </label>
          {obra('Proyecto', 'proyecto', 'proyectos')}
          {obra('Cliente', 'cliente', 'clientes')}
          {lista('Solicitante', 'solicitante', personas.solicitantes)}
          {lista('Receptor', 'receptor', personas.receptores)}
          <label>
            Conductor
            <input value={f.conductor} onChange={set('conductor')} placeholder="Nombre o parte del nombre" />
          </label>
          <CampoEntero
            key={limpiezas}
            etiqueta="Número de servicio"
            min={1}
            max={999999999999}
            valor={f.servicio === '' ? null : f.servicio}
            onCambio={(v) => setF((x) => ({ ...x, servicio: v ?? '' }))}
          />
          <label>
            Estado
            <select value={f.estado} onChange={set('estado')}>
              <option value="">Todos</option>
              {ESTADOS.map(([grupo, estados]) => (
                <optgroup key={grupo} label={grupo}>
                  {estados.map(([v, t]) => (
                    <option key={v} value={v}>
                      {t}
                    </option>
                  ))}
                </optgroup>
              ))}
            </select>
          </label>
        </div>
        <ListaBusqueda
          etiqueta="Materiales"
          opciones={opcionesMaterial}
          valor={null}
          onCambio={(v) => {
            const m = (maestros.catalogo || []).find((x) => x.id === v)
            if (m) setMateriales((xs) => [...xs, m])
          }}
          placeholder="Escribe el código o el nombre…"
          ayuda="Deja las solicitudes y remisiones que tengan alguno de estos materiales."
        />
        {materiales.length > 0 && (
          <ul className="chips" aria-label="Materiales elegidos">
            {materiales.map((m) => (
              <li key={m.id}>
                {m.codigo} · {m.nombre}{' '}
                <button
                  type="button"
                  className="btn-icono"
                  aria-label={`Quitar ${m.nombre}`}
                  onClick={() => setMateriales((xs) => xs.filter((x) => x.id !== m.id))}
                >
                  <Icono n="x" size={16} />
                </button>
              </li>
            ))}
          </ul>
        )}
        {error && (
          <p className="msg-error" role="alert">
            <Icono n="alerta" size={18} />
            {error}
          </p>
        )}
        {acotado && (
          <p className="msg-aviso" role="status">
            <Icono n="alerta" size={18} />
            El Excel bajó, pero no trae todo: el resultado es muy grande. La hoja «Filtros» dice qué falta. Acorta el
            periodo o agrega otro filtro y descárgalo de nuevo.
          </p>
        )}
        <div className="fila-botones">
          <button
            type="button"
            className="btn btn-sec"
            onClick={() => (setF(VACIO), setMateriales([]), setLimpiezas((n) => n + 1), setError(''))}
          >
            Limpiar filtros
          </button>
          <button type="button" className="btn btn-pri" onClick={bajar} disabled={bajando}>
            <Icono n="excel" size={18} /> {bajando ? 'Armando el Excel…' : 'Descargar Excel'}
          </button>
        </div>
      </section>
    </div>
  )
}
