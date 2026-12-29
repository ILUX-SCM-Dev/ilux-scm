import Icono from './Icono.jsx'

// AUD-114: bajo el estado, lo que falta y quién lo hace. Las frases salen de queSigue.js
export default function QueSigue({ sigue }) {
  if (!sigue) return null
  return (
    <p className={`que-sigue${sigue.toca ? ' que-sigue-toca' : ''}`}>
      <Icono n="info" size={20} />
      <span>
        <strong>{sigue.toca ? 'Te toca a ti:' : 'Qué sigue:'}</strong> {sigue.texto}
      </span>
    </p>
  )
}
