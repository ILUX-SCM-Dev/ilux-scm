// AUD-129: lo que la persona está llenando y todavía no ha guardado ni firmado se queda en el celular, para que siga ahí
// si sale por el menú, recarga la página o el celular cierra la app. Una copia por usuario y por documento (`que`).
// Se borra al terminar y al cerrar sesión (D11): va en el almacén `datos`, que se vacía al salir. Después de salir ya no
// se puede volver a escribir (marca de la sesión local, AUD-19).
import { guardarSiVigente, leerDato, marcaSesion, quitarDato } from './almacen.js'

const NADA = async () => {}

// Devuelve lo que había ({ valor }, o null) y cómo guardarlo o borrarlo. Nunca falla: si el celular no deja guardar, la
// pantalla funciona igual, solo que sin copia
export async function abrirAMedias(usuarioId, que) {
  const clave = `a_medias_${usuarioId}_${que}`
  try {
    const marca = await marcaSesion()
    return {
      valor: await leerDato(clave),
      guardar: (valor) => guardarSiVigente(clave, valor, { marca }).catch(NADA),
      borrar: () => quitarDato(clave).catch(NADA),
    }
  } catch {
    return { valor: null, guardar: NADA, borrar: NADA }
  }
}
