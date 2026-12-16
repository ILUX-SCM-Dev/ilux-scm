// Copia local en IndexedDB para trabajar sin señal (#25, D11, docs/diseno/05-sin-conexion.md).
// Dos almacenes: "datos" (clave → valor: paquete del servidor, sesión) y "cola" (acciones por enviar, en orden).
// Se borra entero al cerrar sesión (D25).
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

export async function borrarTodo() {
  const base = await db()
  const tx = base.transaction(['datos', 'cola'], 'readwrite')
  await Promise.all([tx.objectStore('datos').clear(), tx.objectStore('cola').clear(), tx.done])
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
