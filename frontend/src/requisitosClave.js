// Lo que se puede ir marcando mientras la persona escribe (AUD-117). Es una guía: la regla la aplica el servidor (D33)
export const MINIMO = 10

export function requisitosClave(nueva, repetir) {
  const largo = [...nueva].length
  return [
    {
      id: 'largo',
      cumple: largo >= MINIMO,
      texto: `${MINIMO} caracteres o más${largo > 0 && largo < MINIMO ? ` (llevas ${largo})` : ''}`,
      falta: largo
        ? `Es muy corta: le faltan ${MINIMO - largo} para llegar a ${MINIMO}.`
        : 'Escribe tu contraseña nueva.',
    },
    {
      id: 'letras',
      cumple: largo > 0 && !/^\d+$/.test(nueva),
      texto: 'Que no sean solo números',
      falta: 'Tiene solo números. Agrégale letras.',
    },
    {
      id: 'iguales',
      cumple: largo > 0 && nueva === repetir,
      texto: 'Las dos contraseñas son iguales',
      falta: repetir ? 'No es igual a la de arriba. Toca «Mostrar» para compararlas.' : 'Escríbela otra vez.',
    },
  ]
}
