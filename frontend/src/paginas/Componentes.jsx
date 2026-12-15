import { useState } from 'react'
import {
  CampoDecimal,
  CampoEntero,
  CampoFecha,
  CampoSiNo,
  ListaBusqueda,
  TextoSugerencias,
} from '../componentes/campos/index.js'
import { hoy } from '../formato.js'

// Vitrina de los campos (#24), solo en desarrollo (npm run dev -> /componentes). Datos inventados.
const PROYECTOS = [
  { valor: 1, etiqueta: 'Subestación Norte', detalle: 'Cliente de ejemplo A' },
  { valor: 2, etiqueta: 'Edificio Torre Sur', detalle: 'Cliente de ejemplo B' },
  { valor: 3, etiqueta: 'Planta de tratamiento', detalle: 'Cliente de ejemplo A' },
  { valor: 4, etiqueta: 'Iluminación vía Las Palmas', detalle: 'Cliente de ejemplo C' },
]
const CONDUCTORES = ['Juan Pérez', 'Juana Ríos', 'Pedro Gómez']

export default function Componentes() {
  const [v, setV] = useState({
    servicio: 1234567,
    tecnicos: 2,
    horas: 1.5,
    vehiculo: null,
    fecha: null,
    proyecto: null,
    conductor: '',
  })
  const poner = (k) => (x) => setV((a) => ({ ...a, [k]: x }))
  return (
    <div className="stack">
      <div className="cab-pagina">
        <h1>Componentes de formulario</h1>
        <p className="muted">Vitrina de #24. Solo existe en desarrollo.</p>
      </div>
      <section className="card">
        <div className="grid2">
          <CampoEntero
            etiqueta="Número de servicio"
            destacado
            valor={v.servicio}
            onCambio={poner('servicio')}
            ayuda="Entero con separador de miles, en rojo y negrita."
          />
          <CampoEntero etiqueta="Técnicos" valor={v.tecnicos} onCambio={poner('tecnicos')} min={0} max={99} />
          <CampoDecimal etiqueta="Horas" valor={v.horas} onCambio={poner('horas')} min={0} ayuda="Con coma: 1,5" />
          <CampoFecha etiqueta="Fecha requerida" requerido valor={v.fecha} onCambio={poner('fecha')} min={hoy()} />
          <CampoSiNo etiqueta="¿Vehículo de la empresa?" valor={v.vehiculo} onCambio={poner('vehiculo')} />
          <ListaBusqueda
            etiqueta="Proyecto"
            requerido
            opciones={PROYECTOS}
            valor={v.proyecto}
            onCambio={poner('proyecto')}
            ayuda="Solo se elige de la lista (D21)."
          />
          <TextoSugerencias
            etiqueta="Conductor"
            valor={v.conductor}
            onCambio={poner('conductor')}
            sugerencias={CONDUCTORES}
            ayuda="Texto libre con sugerencias (D15)."
          />
        </div>
      </section>
      <section className="card">
        <h2>Valores que irían a la API</h2>
        <pre className="ayuda">{JSON.stringify(v, null, 2)}</pre>
      </section>
    </div>
  )
}
