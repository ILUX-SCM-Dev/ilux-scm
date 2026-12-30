import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import { api, prepararCsrf } from './api'
import { leer, guardar, setUnidades } from './util'
import {
  borrarAlSalir,
  colaGuardar,
  colaListar,
  colaQuitar,
  guardarDato,
  leerDato,
  migrarDesdeLocalStorage,
} from './sinconexion/almacen.js'
import { accionRemision, CAIDAS, entidadDe, esTemporal, procesar, sesionVigente } from './sinconexion/cola.js'
import { agrupar } from './vivo/agrupar.js'
import { conectarAvisos } from './vivo/avisos.js'
import { armarRecuperacion, cadena } from './solicitudes/recuperar.js'
import { guardarEnCurso, leerEnCurso } from './solicitudes/formulario.js'
import { plural } from './formato.js'

const Ctx = createContext(null)
// eslint-disable-next-line react-refresh/only-export-components -- el hook y su proveedor van juntos
export const useApp = () => useContext(Ctx)

export function AppProvider({ children }) {
  // El usuario se guarda en el celular para trabajar sin señal; la sesión real es la cookie del servidor
  const [user, setUser] = useState(() => leer('ilux_user', null))
  const userRef = useRef(user)
  userRef.current = user
  // Catálogo, proyectos, unidades y receptores: copia local en IndexedDB (#25). Se llena al abrir.
  const [maestros, setMaestros] = useState({
    catalogo: [],
    proyectos: [],
    clientes: [],
    unidades: [],
    remisiones: [],
  })
  // Nombre, logo y color de la empresa (#63). Se guardan para mostrarlos sin señal
  const [empresa, setEmpresa] = useState(() => leer('scm_empresa', null))
  const cargarEmpresa = useCallback(async () => {
    try {
      const e = await api.publico('/configuracion/publica/')
      guardar('scm_empresa', e)
      setEmpresa(e)
    } catch {
      /* sin red: se usa la guardada */
    }
  }, [])
  useEffect(() => {
    cargarEmpresa()
  }, [cargarEmpresa])
  useEffect(() => {
    // El color principal de la empresa reemplaza el de la app; los tonos derivados salen solos en styles.css
    if (empresa?.color_principal) document.documentElement.style.setProperty('--ambar', empresa.color_principal)
    document.title = `${empresa?.nombre ? empresa.nombre + ' – ' : ''}SCM Control de Materiales`
  }, [empresa])
  useEffect(() => setUnidades(maestros.unidades), [maestros.unidades])
  const [online, setOnline] = useState(navigator.onLine)
  const [notificaciones, setNotificaciones] = useState({ no_leidas: 0, results: [] }) // #66
  const [colaTodas, setColaEstado] = useState([]) // todo lo que hay en el celular, de cualquier cuenta
  // Cada inicio o cierre de sesión (o cambio de cuenta en otra pestaña) abre una "sesión local" nueva: una respuesta
  // que llegue tarde de la anterior se descarta y no vuelve a llenar datos (AUD-02)
  const sesionLocal = useRef(0)
  const nuevaSesionLocal = () => (sesionLocal.current += 1)
  const [toast, setToast] = useState(null)
  const [version, setVersion] = useState(0) // sube cuando algo cambia en el servidor (para refrescar listas)
  const enviando = useRef(false)

  const avisar = useCallback((texto, tipo = 'ok') => {
    setToast({ texto, tipo, id: Date.now() })
  }, [])
  useEffect(() => {
    if (!toast) return
    const t = setTimeout(() => setToast(null), Math.max(4200, String(toast.texto).length * 80)) // un texto largo se lee con calma
    return () => clearTimeout(t)
  }, [toast])

  const leerCola = useCallback(async () => {
    try {
      const c = await colaListar()
      setColaEstado(c)
      return c
    } catch {
      return []
    }
  }, [])

  // Al abrir: copia local desde IndexedDB y, una sola vez, la cola vieja de localStorage
  useEffect(() => {
    ;(async () => {
      try {
        const u = leer('ilux_user', null)
        if (u) await migrarDesdeLocalStorage((p, creada) => accionRemision(p, u.id, creada))
        const paquete = await leerDato('paquete')
        if (paquete) setMaestros({ clientes: [], remisiones: [], ...paquete })
      } catch {
        /* navegador sin IndexedDB (modo privado antiguo): se trabaja solo con señal */
      }
      leerCola()
    })()
  }, [leerCola])

  // ---- sesión
  const login = useCallback(async (username, password) => {
    await prepararCsrf()
    const r = await api.post('/auth/login/', { username, password })
    nuevaSesionLocal()
    guardar('ilux_user', r.user)
    setUser(r.user)
  }, [])

  // Después de cambiar la contraseña (#20) el servidor devuelve el usuario actualizado
  const actualizarUsuario = useCallback((u) => {
    guardar('ilux_user', u)
    setUser(u)
  }, [])

  const salir = useCallback(async () => {
    const yo = leer('ilux_user', null)
    const pendientes = (await colaListar().catch(() => [])).filter(
      (a) => a.estado === 'pendiente' && a.usuarioId === yo?.id,
    ).length
    if (
      pendientes &&
      !window.confirm(
        `Tienes ${plural(pendientes, 'acción', 'acciones')} sin enviar al servidor. Si sales ahora se pierde lo que falta. ¿Salir de todas formas?`,
      )
    )
      return
    nuevaSesionLocal() // lo que esté en camino de esta sesión ya no se aplica
    try {
      await api.post('/auth/logout/')
    } catch {
      /* sin red: se cierra igual en este dispositivo */
    }
    // La copia local de esta cuenta se borra al cerrar sesión (D25); la de otra cuenta con sesión vencida, no
    await borrarAlSalir(yo?.id).catch(() => {})
    guardar('ilux_user', null)
    guardar('ilux_borrador_actual', null)
    setMaestros({ catalogo: [], proyectos: [], clientes: [], unidades: [], remisiones: [] })
    setNotificaciones({ no_leidas: 0, results: [] })
    setUser(null)
    await leerCola()
  }, [leerCola])

  // Sesión vencida: se sale de la cuenta, pero su cola se conserva para cuando vuelva a entrar (D11)
  useEffect(() => {
    const f = () => {
      nuevaSesionLocal()
      guardar('ilux_user', null)
      setUser(null)
    }
    window.addEventListener('ilux:sesion-vencida', f)
    return () => window.removeEventListener('ilux:sesion-vencida', f)
  }, [])

  // Otra pestaña entró con otra cuenta o salió: esta pestaña la sigue (AUD-02)
  useEffect(() => {
    const f = (e) => {
      if (e.key !== 'ilux_user' && e.key !== null) return
      const u = leer('ilux_user', null)
      if (userRef.current?.id !== u?.id) {
        nuevaSesionLocal()
        if (!u) setMaestros({ catalogo: [], proyectos: [], clientes: [], unidades: [], remisiones: [] })
      }
      setUser(u)
      leerCola()
    }
    window.addEventListener('storage', f)
    return () => window.removeEventListener('storage', f)
  }, [leerCola])

  // Al abrir: cookie CSRF lista y, con señal, confirmar con el servidor que la sesión sigue viva (un 401 la cierra)
  useEffect(() => {
    try {
      localStorage.removeItem('ilux_token') // resto de la versión con token (antes del #62)
    } catch {
      /* sin almacenamiento */
    }
    prepararCsrf()
    if (leer('ilux_user', null) && navigator.onLine) {
      const s = sesionLocal.current
      api
        .get('/auth/yo/')
        .then((u) => {
          if (s !== sesionLocal.current) return // ya salió o cambió de cuenta mientras tanto
          guardar('ilux_user', u)
          setUser(u)
        })
        .catch(() => {
          /* 401: ya lo maneja ilux:sesion-vencida; sin red: se sigue con el usuario guardado */
        })
    }
  }, [])

  // ---- conexión
  useEffect(() => {
    const on = () => setOnline(true)
    const off = () => setOnline(false)
    window.addEventListener('online', on)
    window.addEventListener('offline', off)
    return () => {
      window.removeEventListener('online', on)
      window.removeEventListener('offline', off)
    }
  }, [])

  // ---- catálogo, proyectos y remisiones en camino (se guardan en el dispositivo para trabajar sin señal)
  // Si ya hay una descarga del paquete en camino, se reutiliza (AUD-10: al volver la red la piden a la vez el
  // efecto de "online" y la reconexión del canal; no hace falta pedirlo dos veces)
  const paqueteEnCamino = useRef(null)
  const cargarMaestros = useCallback(() => {
    if (!paqueteEnCamino.current)
      paqueteEnCamino.current = cargarPaquete().finally(() => {
        paqueteEnCamino.current = null
      })
    return paqueteEnCamino.current
  }, [])
  const cargarPaquete = async () => {
    const s = sesionLocal.current
    try {
      // Un solo paquete con todo lo que se necesita sin señal (#25). El catálogo es casi todo el peso: se manda la
      // huella del que ya está guardado y solo baja si cambió (AUD-81)
      const previo = await leerDato('paquete').catch(() => null)
      const huella = previo?.catalogo ? previo.catalogo_huella : null
      const p = await api.get('/sincronizacion/paquete/' + (huella ? `?catalogo=${huella}` : ''))
      if (s !== sesionLocal.current) return false // llegó después de salir o de cambiar de cuenta
      const paquete = {
        catalogo: p.catalogo ?? previo?.catalogo ?? [], // null: es el mismo que ya estaba
        catalogo_huella: p.catalogo_huella,
        proyectos: p.proyectos, // con cliente y cliente_nombre (#65): al elegir el proyecto, el cliente se llena solo
        clientes: p.clientes || [],
        unidades: p.unidades,
        remisiones: p.remisiones || [], // en camino, para recibir sin señal (#48, D11)
      }
      await guardarDato('paquete', paquete).catch(() => {})
      await guardarDato('paquete_generado', p.generado).catch(() => {})
      setMaestros(paquete)
      if (p.empresa) {
        guardar('scm_empresa', p.empresa)
        setEmpresa(p.empresa)
      }
      return true
    } catch {
      return false
    }
  }

  useEffect(() => {
    if (user && online) cargarMaestros()
  }, [user, online, cargarMaestros])

  // ---- cola de acciones hechas sin señal (#25): solicitudes y recepciones (ejecutarAccion, más abajo)

  // Envía lo pendiente en orden. `forzar` ignora la espera entre reintentos (botón "Reintentar ahora").
  // Si ya se está enviando, se anota otra vuelta al terminar (lo que llegó mientras tanto no espera 30 s).
  // Entre pestañas se usa un candado del navegador (Web Locks) para que dos pestañas no procesen a la vez (AUD-08).
  const otraVuelta = useRef(false)
  const enviarCola = useCallback(
    async (forzar = false) => {
      const u = leer('ilux_user', null)
      if (!u) return 0
      if (enviando.current) {
        otraVuelta.current = true
        return 0
      }
      enviando.current = true
      let total = { enviadas: 0, rechazadas: 0, bloqueadas: 0 }
      const vuelta = async () => {
        const acciones = await colaListar()
        return procesar(forzar ? acciones.map((x) => ({ ...x, proximoIntento: 0 })) : acciones, {
          usuarioId: u.id,
          enviar: api.accion,
          guardar: colaGuardar,
          quitar: colaQuitar,
        })
      }
      const conCandado = (fn) =>
        navigator.locks?.request
          ? navigator.locks.request('scm-cola', { ifAvailable: true }, (candado) => (candado ? fn() : null))
          : fn()
      try {
        do {
          otraVuelta.current = false
          const r = await conCandado(vuelta)
          if (!r) break // otra pestaña la está procesando: ella se encarga
          total = {
            enviadas: total.enviadas + r.enviadas,
            rechazadas: total.rechazadas + r.rechazadas,
            bloqueadas: total.bloqueadas + (r.bloqueadas || 0),
          }
          if (r.detenida) break
        } while (otraVuelta.current)
      } catch {
        /* IndexedDB no disponible */
      } finally {
        enviando.current = false
        await leerCola()
      }
      if (total.enviadas) {
        setVersion((v) => v + 1)
        avisar(`${plural(total.enviadas, 'acción enviada', 'acciones enviadas')} al servidor.`)
      }
      if (total.rechazadas || total.bloqueadas)
        avisar(
          `${plural(total.rechazadas + total.bloqueadas, 'acción', 'acciones')} sin enviar (por un rechazo o por esperar a una anterior): revisa Pendientes.`,
          'error',
        )
      return total.enviadas
    },
    [avisar, leerCola],
  )

  // Hace una acción ya mismo si se puede, o la deja en la cola (#31). Para no saltarse el orden, si ya hay algo
  // pendiente de esta cuenta, la nueva va detrás. Devuelve { datos } si el servidor respondió, { encolada: true }
  // si quedó para después; si el servidor la rechaza por una regla, lanza el error (no se encola).
  // AUD-08: si la misma entidad ya tiene una acción rechazada o detenida, no se acepta otra encima: primero hay que
  // recuperarla desde Pendientes (si no, llevaría una versión que el servidor ya no tiene).
  // AUD-11: si no se puede guardar en la cola del celular, se lanza un error claro: nunca se informa como hecho.
  const ejecutarAccion = useCallback(
    async (accion) => {
      const todas = await colaListar().catch(() => [])
      const propias = todas.filter((a) => a.usuarioId === accion.usuarioId)
      const entidad = entidadDe(accion)
      const caida = propias.find((a) => CAIDAS.includes(a.estado) && entidadDe(a) === entidad)
      if (caida) {
        const e = new Error(
          `Esta solicitud tiene una acción sin enviar en Pendientes («${caida.resumen}»: ${caida.error}). Recupérala desde Pendientes antes de seguir.`,
        )
        e.codigo = 'cadena_detenida'
        throw e
      }
      if (navigator.onLine && !propias.some((a) => a.estado === 'pendiente')) {
        try {
          return { datos: await api.accion(accion) }
        } catch (e) {
          if (!esTemporal(e)) throw e
        }
      }
      try {
        await colaGuardar(accion)
      } catch (e) {
        throw new Error(`No se pudo guardar en este celular (${e.message}). No se envió nada: inténtalo de nuevo.`, {
          cause: e,
        })
      }
      await leerCola()
      if (navigator.onLine) enviarCola()
      return { encolada: true }
    },
    [leerCola, enviarCola],
  )

  // AUD-08: recupera en el formulario una solicitud cuya cadena se detuvo y, solo después de guardarla en el
  // celular, quita sus acciones de la cola. Necesita señal (hay que preguntar al servidor versión y estado).
  const recuperarCadena = useCallback(
    async (entidad) => {
      const u = leer('ilux_user', null)
      if (!u) return null
      const acciones = await colaListar()
      const { form, aviso } = await armarRecuperacion({
        acciones,
        entidad,
        usuarioId: u.id,
        api,
        catalogo: maestros.catalogo,
      })
      const actual = await leerEnCurso(u.id)
      if (
        actual &&
        actual.id !== form.id &&
        actual.sinGuardar &&
        !window.confirm(
          'Tienes otra solicitud con cambios sin guardar en este celular. ¿Reemplazarla por la recuperada?',
        )
      )
        return null
      await guardarEnCurso(u.id, form) // primero se guarda lo recuperado; si falla, no se quita nada de la cola
      for (const a of cadena(acciones, entidad, u.id)) await colaQuitar(a.id)
      await leerCola()
      return aviso
    },
    [maestros.catalogo, leerCola],
  )

  // Solo se descarta una acción de la cuenta con sesión
  const descartarCola = useCallback(
    async (id) => {
      const u = leer('ilux_user', null)
      const a = (await colaListar()).find((x) => x.id === id)
      if (a && u && a.usuarioId === u.id) await colaQuitar(id)
      await leerCola()
    },
    [leerCola],
  )

  // Lo que se muestra y se cuenta es solo de la cuenta con sesión (AUD-02). De las demás, solo cuántas esperan
  const cola = useMemo(() => colaTodas.filter((a) => user && a.usuarioId === user.id), [colaTodas, user])
  const colaAjena = user ? colaTodas.filter((a) => a.usuarioId !== user.id && a.estado === 'pendiente').length : 0
  const pendientes = cola.filter((a) => a.estado === 'pendiente').length
  // Al volver la señal (o al abrir con señal) se envía lo que haya en IndexedDB, aunque otra pestaña lo haya puesto
  useEffect(() => {
    if (user && online) enviarCola()
  }, [user, online, enviarCola])
  // Mientras quede algo pendiente, se reintenta cada 30 s (respetando la espera de cada acción)
  useEffect(() => {
    if (!user || !online || !pendientes) return
    const t = setInterval(enviarCola, 30000)
    return () => clearInterval(t)
  }, [user, online, pendientes, enviarCola])

  // ---- Avisos en vivo (#66, D22) ----------------------------------------------------------------------------
  // AUD-12: cada carga lleva un número; solo se aplica la respuesta de la última pedida (una vieja que llegue tarde
  // no pisa a una nueva) y marcar como leídas invalida las cargas que ya iban en camino.
  const turnoNotif = useRef(0)
  // #55: los avisos que esta cuenta ya tenía; al reconectar, los que no estaban y siguen sin leer llegaron sin señal
  const conocidas = useRef(null)
  const cargarNotificaciones = useCallback(
    async ({ alVolver = false } = {}) => {
      const s = sesionLocal.current
      const turno = ++turnoNotif.current
      try {
        const r = await api.get('/notificaciones/')
        if (s !== sesionLocal.current || turno !== turnoNotif.current) return
        const antes = conocidas.current
        conocidas.current = new Set(r.results.map((x) => x.id))
        setNotificaciones(r)
        const nuevas = alVolver && antes ? r.results.filter((x) => !x.leida_en && !antes.has(x.id)).length : 0
        if (nuevas)
          avisar(
            nuevas === 1
              ? 'Mientras no tenías señal llegó 1 aviso. Míralo en la campana.'
              : `Mientras no tenías señal llegaron ${nuevas} avisos. Míralos en la campana.`,
          )
      } catch {
        /* sin señal: se piden al volver */
      }
    },
    [avisar],
  )
  const marcarLeidas = useCallback(
    async (ids) => {
      turnoNotif.current += 1 // lo que venía en camino ya no vale
      const ahora = new Date().toISOString()
      setNotificaciones((n) => {
        const marcar = (x) => !x.leida_en && (!ids || ids.includes(x.id))
        const cuantas = n.results.filter(marcar).length
        return {
          no_leidas: ids ? Math.max(0, n.no_leidas - cuantas) : 0,
          results: n.results.map((x) => (marcar(x) ? { ...x, leida_en: ahora } : x)),
        }
      })
      try {
        await api.post('/notificaciones/leer/', ids ? { ids } : { todas: true })
      } finally {
        await cargarNotificaciones() // lo que diga el servidor manda
      }
    },
    [cargarNotificaciones],
  )
  // Otra cuenta (o ninguna): las notificaciones de la anterior no se ven ni un instante
  useEffect(() => {
    turnoNotif.current += 1
    conocidas.current = null // #55: lo de la cuenta anterior no cuenta como «llegó sin señal»
    setNotificaciones({ no_leidas: 0, results: [] })
  }, [user?.id])
  // AUD-73: con mucho movimiento llegan varios avisos por segundo. Cada cosa se pide una vez, y otra al final si llegó
  // algo más. Si el paquete ya venía bajando, se espera y se pide de nuevo: pudo salir antes del cambio.
  const alAvisar = useRef(null)
  useEffect(() => {
    if (!user?.id) return
    const paquete = agrupar(async () => {
      await paqueteEnCamino.current
      await cargarMaestros()
    }, 5000)
    const notificaciones = agrupar(cargarNotificaciones, 2000)
    alAvisar.current = { paquete, notificaciones }
    return () => {
      paquete.cancelar()
      notificaciones.cancelar()
      alAvisar.current = null
    }
  }, [user?.id, cargarMaestros, cargarNotificaciones])
  const alAvisoRef = useRef(null)
  alAvisoRef.current = (m) => {
    // Las pantallas abiertas escuchan 'ilux:aviso' y vuelven a pedir lo suyo a la API
    window.dispatchEvent(new CustomEvent('ilux:aviso', { detail: m }))
    const pedir = alAvisar.current
    if (!pedir) return
    if (m.tipo === 'catalogo.cambio' || m.tipo === 'proyectos.cambio') pedir.paquete()
    // Quien recibe guarda en el celular las remisiones en camino: se actualizan cuando una cambia (#48)
    else if (m.tipo.startsWith('remision.') && user?.permisos?.includes('remision.recibir')) pedir.paquete()
    // Un aviso dirigido a esta persona: cambia la campana, también si es de una remisión (AUD-133)
    if (!m.tipo.endsWith('.cambio')) pedir.notificaciones()
  }
  // AUD-10: ¿esta cuenta ya tuvo una conexión antes? Se recuerda aunque el efecto se rehaga al perder y volver la
  // red; solo se reinicia al cambiar de cuenta. Así la primera conexión tras volver la red cuenta como reconexión.
  const conexionPrevia = useRef({ usuario: null, hubo: false })
  const [enVivo, setEnVivo] = useState(false) // el canal de avisos está abierto (se ve en la cabecera)
  useEffect(() => {
    if (!user || !online || typeof WebSocket === 'undefined') return
    if (conexionPrevia.current.usuario !== user.id) conexionPrevia.current = { usuario: user.id, hubo: false }
    const cerrar = conectarAvisos({
      alAviso: (m) => alAvisoRef.current(m),
      alCaer: () => setEnVivo(false),
      alConectar: () => {
        setEnVivo(true)
        // Al (re)conectar se recupera lo que pudo perderse mientras el canal estuvo caído: notificaciones, copia
        // local (si ya va en camino por la vuelta de la red, se reutiliza) y la pantalla abierta ('reconexion')
        cargarNotificaciones({ alVolver: conexionPrevia.current.hubo })
        if (conexionPrevia.current.hubo) {
          cargarMaestros()
          window.dispatchEvent(new CustomEvent('ilux:aviso', { detail: { tipo: 'reconexion', id: '*' } }))
        }
        conexionPrevia.current.hubo = true
      },
      // Antes de reintentar se pregunta a la API: si la sesión venció (401) la app sale y no se reintenta
      antesDeReconectar: () =>
        api
          .get('/auth/yo/')
          .then(() => true)
          .catch((e) => e.status !== 401),
      // Sesión cerrada en el servidor o usuario desactivado: /auth/yo/ responde 401 y la app sale
      alFin: () => api.get('/auth/yo/').catch(() => {}),
    })
    return () => {
      cerrar()
      setEnVivo(false)
    }
  }, [user?.id, online, cargarNotificaciones, cargarMaestros]) // eslint-disable-line react-hooks/exhaustive-deps

  // Sin señal la sesión vale hasta la hora que dio el servidor al iniciar (#25); después hay que entrar con señal
  const [, setReloj] = useState(0)
  useEffect(() => {
    const t = setInterval(() => setReloj((x) => x + 1), 60000)
    return () => clearInterval(t)
  }, [])
  const sesionVencidaSinSenal = Boolean(user) && !online && !sesionVigente(user)

  const valor = {
    user,
    actualizarUsuario,
    empresa,
    cargarEmpresa,
    login,
    salir,
    maestros,
    cargarMaestros,
    online,
    cola,
    colaAjena,
    pendientes,
    sesionVencidaSinSenal,
    enviarCola,
    ejecutarAccion,
    recuperarCadena,
    descartarCola,
    notificaciones,
    enVivo,
    cargarNotificaciones,
    marcarLeidas,
    toast,
    avisar,
    version,
    refrescar: () => setVersion((v) => v + 1),
    // Permisos del perfil que manda el servidor (#19). Solo decide qué se muestra: la API vuelve a revisar.
    puede: (accion) => Boolean(user?.permisos?.includes(accion)),
  }
  return <Ctx.Provider value={valor}>{children}</Ctx.Provider>
}
