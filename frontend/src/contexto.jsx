import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import { api, prepararCsrf } from './api'
import { leer, guardar, setUnidades } from './util'
import {
  borrarTodo,
  colaGuardar,
  colaListar,
  colaQuitar,
  guardarDato,
  leerDato,
  migrarDesdeLocalStorage,
} from './sinconexion/almacen.js'
import { accionRemision, procesar, sesionVigente } from './sinconexion/cola.js'

const Ctx = createContext(null)
// eslint-disable-next-line react-refresh/only-export-components -- el hook y su proveedor van juntos
export const useApp = () => useContext(Ctx)

export function AppProvider({ children }) {
  // El usuario se guarda en el celular para trabajar sin señal; la sesión real es la cookie del servidor
  const [user, setUser] = useState(() => leer('ilux_user', null))
  // Catálogo, proyectos, unidades y receptores: copia local en IndexedDB (#25). Se llena al abrir.
  const [maestros, setMaestros] = useState({ catalogo: [], proyectos: [], clientes: [], empleados: [], unidades: [] })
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
  const [cola, setColaEstado] = useState([])
  const [toast, setToast] = useState(null)
  const [version, setVersion] = useState(0) // sube cuando algo cambia en el servidor (para refrescar listas)
  const enviando = useRef(false)

  const avisar = useCallback((texto, tipo = 'ok') => {
    setToast({ texto, tipo, id: Date.now() })
  }, [])
  useEffect(() => {
    if (!toast) return
    const t = setTimeout(() => setToast(null), 4200)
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
        if (paquete) setMaestros({ clientes: [], ...paquete })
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
    guardar('ilux_user', r.user)
    setUser(r.user)
  }, [])

  // Después de cambiar la contraseña (#20) el servidor devuelve el usuario actualizado
  const actualizarUsuario = useCallback((u) => {
    guardar('ilux_user', u)
    setUser(u)
  }, [])

  const salir = useCallback(async () => {
    const pendientes = (await colaListar().catch(() => [])).filter((a) => a.estado === 'pendiente').length
    if (
      pendientes &&
      !window.confirm(
        `Tienes ${pendientes} acción(es) sin enviar al servidor. Si sales ahora se pierden. ¿Salir de todas formas?`,
      )
    )
      return
    try {
      await api.post('/auth/logout/')
    } catch {
      /* sin red: se cierra igual en este dispositivo */
    }
    // La copia local se borra al cerrar sesión (D25): otro usuario del mismo celular no la ve
    await borrarTodo().catch(() => {})
    guardar('ilux_user', null)
    guardar('ilux_borrador_actual', null)
    setColaEstado([])
    setMaestros({ catalogo: [], proyectos: [], clientes: [], empleados: [], unidades: [] })
    setUser(null)
  }, [])

  useEffect(() => {
    const f = () => {
      guardar('ilux_user', null)
      setUser(null)
    }
    window.addEventListener('ilux:sesion-vencida', f)
    return () => window.removeEventListener('ilux:sesion-vencida', f)
  }, [])

  // Al abrir: cookie CSRF lista y, con señal, confirmar con el servidor que la sesión sigue viva (un 401 la cierra)
  useEffect(() => {
    try {
      localStorage.removeItem('ilux_token') // resto de la versión con token (antes del #62)
    } catch {
      /* sin almacenamiento */
    }
    prepararCsrf()
    if (leer('ilux_user', null) && navigator.onLine) {
      api
        .get('/auth/yo/')
        .then((u) => {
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

  // ---- catálogo, proyectos y empleados (se guardan en el dispositivo para trabajar sin señal)
  const cargarMaestros = useCallback(async () => {
    try {
      // Un solo paquete con todo lo que se necesita sin señal (#25)
      const p = await api.get('/sincronizacion/paquete/')
      const paquete = {
        catalogo: p.catalogo,
        proyectos: p.proyectos, // con cliente y cliente_nombre (#65): al elegir el proyecto, el cliente se llena solo
        clientes: p.clientes || [],
        empleados: p.empleados,
        unidades: p.unidades,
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
  }, [])

  useEffect(() => {
    if (user && online) cargarMaestros()
  }, [user, online, cargarMaestros])

  const porCodigo = useMemo(() => {
    const m = new Map()
    maestros.catalogo.forEach((x) => m.set(String(x.codigo).toUpperCase(), x))
    return m
  }, [maestros.catalogo])

  // ---- cola de acciones hechas sin señal (#25). Hoy: remisiones firmadas; luego solicitudes y recepciones
  const encolar = useCallback(
    async (payload) => {
      await colaGuardar(accionRemision(payload, user?.id))
      await leerCola()
    },
    [user, leerCola],
  )

  // Envía lo pendiente en orden. `forzar` ignora la espera entre reintentos (botón "Reintentar ahora")
  const enviarCola = useCallback(
    async (forzar = false) => {
      const u = leer('ilux_user', null)
      if (enviando.current || !u) return 0
      enviando.current = true
      let resultado = { enviadas: 0, rechazadas: 0 }
      try {
        const acciones = await colaListar()
        resultado = await procesar(forzar ? acciones.map((x) => ({ ...x, proximoIntento: 0 })) : acciones, {
          usuarioId: u.id,
          enviar: api.accion,
          guardar: colaGuardar,
          quitar: colaQuitar,
        })
      } catch {
        /* IndexedDB no disponible */
      } finally {
        enviando.current = false
        await leerCola()
      }
      if (resultado.enviadas) {
        setVersion((v) => v + 1)
        avisar(`${resultado.enviadas} acción(es) enviada(s) al servidor.`)
      }
      if (resultado.rechazadas) avisar(`${resultado.rechazadas} acción(es) rechazada(s): revisa Pendientes.`, 'error')
      return resultado.enviadas
    },
    [avisar, leerCola],
  )

  const descartarCola = useCallback(
    async (id) => {
      await colaQuitar(id)
      await leerCola()
    },
    [leerCola],
  )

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
    porCodigo,
    online,
    cola,
    pendientes,
    sesionVencidaSinSenal,
    encolar,
    enviarCola,
    descartarCola,
    toast,
    avisar,
    version,
    refrescar: () => setVersion((v) => v + 1),
    // Permisos del perfil que manda el servidor (#19). Solo decide qué se muestra: la API vuelve a revisar.
    puede: (accion) => Boolean(user?.permisos?.includes(accion)),
  }
  return <Ctx.Provider value={valor}>{children}</Ctx.Provider>
}
