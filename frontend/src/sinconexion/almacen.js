// Copia local en IndexedDB para trabajar sin señal (#25, D11, docs/diseno/05-sin-conexion.md).
// Dos almacenes: "datos" (clave → valor: paquete del servidor, sesión) y "cola" (acciones por enviar, en orden).
// Al cerrar sesión se borra la copia de datos y las acciones de esa cuenta (D25). Las acciones de otra cuenta cuya
// sesión venció se conservan hasta que esa persona vuelva a entrar (05-sin-conexion.md, AUD-02).
import { openDB } from 'idb'

const NOMBRE = 'scm'
const VERSION = 1
let promesa = null

function db() {
  if (!promesa) {
    promesa = openDB(NOMBRE, VERSION, {
      upgrade(base) {
        base.createObjectStore('datos')
        const cola = base.createObjectStore('cola', { keyPath: 'id' })
        cola.createIndex('creada', 'creada')
      },
    })
  }
  return promesa
}

export async function leerDato(clave, defecto = null) {
  const v = await (await db()).get('datos', clave)
  return v === undefined ? defecto : v
}

export async function guardarDato(clave, valor) {
  await (await db()).put('datos', valor, clave)
}

export async function quitarDato(clave) {
  await (await db()).delete('datos', clave)
}

// AUD-19: marca de la sesión local. Cambia cada vez que se borra la copia (cerrar sesión, cambiar de cuenta), en
// IndexedDB y no en memoria, así que también la ve otra pestaña. Una descarga que empezó antes de borrar no puede
// volver a escribir después.
const SESION = '__sesion_local'

export async function marcaSesion() {
  const base = await db()
  const tx = base.transaction('datos', 'readwrite')
  let m = await tx.store.get(SESION)
  if (!m) {
    m = nuevaMarca()
    await tx.store.put(m, SESION)
  }
  await tx.done
  return m
}

function nuevaMarca() {
  return globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random()}`
}

/**
 * Escritura protegida (AUD-19), en una sola transacción:
 * - `marca`: solo escribe si la sesión local sigue siendo la misma de cuando empezó la descarga.
 * - `siMasNueva`: no reemplaza un objeto con `version` mayor que el que llega (respuesta vieja que llega tarde).
 * Devuelve true si escribió.
 */
export async function guardarSiVigente(clave, valor, { marca, siMasNueva = false } = {}) {
  const base = await db()
  const tx = base.transaction('datos', 'readwrite')
  const actual = marca === undefined ? null : await tx.store.get(SESION)
  if (marca !== undefined && actual !== marca) {
    await tx.done
    return false
  }
  if (siMasNueva) {
    const previo = await tx.store.get(clave)
    if (previo?.version != null && valor?.version != null && previo.version > valor.version) {
      await tx.done
      return false
    }
  }
  await tx.store.put(valor, clave)
  await tx.done
  return true
}

/**
 * Leer, unir y escribir en UNA transacción (AUD-34): dos actualizaciones al mismo tiempo no se pisan, porque
 * IndexedDB pone en fila las transacciones `readwrite` sobre el mismo almacén. `unir(previo)` debe ser síncrona
 * (una promesa ajena a IndexedDB cerraría la transacción). Respeta la marca de sesión igual que `guardarSiVigente`.
 * Devuelve lo escrito, o null si no se escribió.
 */
export async function actualizarSiVigente(clave, unir, { marca } = {}) {
  const base = await db()
  const tx = base.transaction('datos', 'readwrite')
  if (marca !== undefined && (await tx.store.get(SESION)) !== marca) {
    await tx.done
    return null
  }
  const nuevo = unir(await tx.store.get(clave))
  await tx.store.put(nuevo, clave)
  await tx.done
  return nuevo
}

// Acciones en el orden en que se hicieron
export async function colaListar() {
  return (await db()).getAllFromIndex('cola', 'creada')
}

export async function colaGuardar(accion) {
  await (await db()).put('cola', accion)
}

export async function colaQuitar(id) {
  await (await db()).delete('cola', id)
}

// Cierre voluntario de `usuarioId`: borra los datos y SUS acciones; las de otras cuentas quedan
export async function borrarAlSalir(usuarioId) {
  const base = await db()
  const tx = base.transaction(['datos', 'cola'], 'readwrite')
  const cola = tx.objectStore('cola')
  const ajenas = (await cola.getAll()).filter((a) => a.usuarioId !== usuarioId).length
  let cursor = await cola.openCursor()
  while (cursor) {
    if (cursor.value.usuarioId === usuarioId) await cursor.delete()
    cursor = await cursor.continue()
  }
  await tx.objectStore('datos').clear()
  await tx.objectStore('datos').put(nuevaMarca(), SESION) // invalida descargas que sigan en curso (AUD-19)
  await tx.done
  return ajenas
}

export async function borrarTodo() {
  const base = await db()
  const tx = base.transaction(['datos', 'cola'], 'readwrite')
  await Promise.all([
    tx
      .objectStore('datos')
      .clear()
      .then(() => tx.objectStore('datos').put(nuevaMarca(), SESION)),
    tx.objectStore('cola').clear(),
    tx.done,
  ])
}

// Versión anterior (localStorage): la cola de remisiones firmadas sin señal pasa a IndexedDB sin perder nada
export async function migrarDesdeLocalStorage(crearAccion) {
  let vieja
  try {
    vieja = JSON.parse(localStorage.getItem('ilux_cola') || '[]')
  } catch {
    vieja = []
  }
  for (const item of vieja) {
    if (item?.payload?.id) await colaGuardar(crearAccion(item.payload, item.creada))
  }
  try {
    for (const k of ['ilux_cola', 'ilux_catalogo', 'ilux_proyectos', 'ilux_empleados', 'scm_unidades'])
      localStorage.removeItem(k)
  } catch {
    /* sin almacenamiento */
  }
  return vieja.length
}
