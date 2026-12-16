import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import { api, prepararCsrf } from './api'
import { leer, guardar, setUnidades } from './util'

const Ctx = createContext(null)
// eslint-disable-next-line react-refresh/only-export-components -- el hook y su proveedor van juntos
export const useApp = () => useContext(Ctx)

export function AppProvider({ children }) {
  // El usuario se guarda en el celular para trabajar sin señal; la sesión real es la cookie del servidor
  const [user, setUser] = useState(() => leer('ilux_user', null))
  const [maestros, setMaestros] = useState(() => ({
    catalogo: leer('ilux_catalogo', []),
    proyectos: leer('ilux_proyectos', []),
    empleados: leer('ilux_empleados', []),
    unidades: leer('scm_unidades', []),
  }))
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
  const [cola, setColaEstado] = useState(() => leer('ilux_cola', []))
  const [toast, setToast] = useState(null)
  const [version, setVersion] = useState(0) // sube cuando algo cambia en el servidor (para refrescar listas)
  const enviando = useRef(false)
  const colaRef = useRef(cola)

  const avisar = useCallback((texto, tipo = 'ok') => {
    setToast({ texto, tipo, id: Date.now() })
  }, [])
  useEffect(() => {
    if (!toast) return
    const t = setTimeout(() => setToast(null), 4200)
    return () => clearTimeout(t)
  }, [toast])

  const setCola = useCallback((c) => {
    colaRef.current = c
    setColaEstado(c)
    guardar('ilux_cola', c)
  }, [])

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
    try {
      await api.post('/auth/logout/')
    } catch {
      /* sin red: se cierra igual en este dispositivo */
    }
    guardar('ilux_user', null)
    guardar('ilux_borrador_actual', null)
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
      const [catalogo, proyectos, empleados, unidades] = await Promise.all([
        api.get('/materiales/catalogo/'),
        api.get('/proyectos/'),
        api.get('/empleados/'),
        api.get('/unidades/'),
      ])
      guardar('ilux_catalogo', catalogo)
      guardar('ilux_proyectos', proyectos)
      guardar('ilux_empleados', empleados)
      guardar('scm_unidades', unidades)
      setMaestros({ catalogo, proyectos, empleados, unidades })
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

  // ---- cola de remisiones firmadas sin señal
  const encolar = useCallback(
    (payload) => {
      setCola([...colaRef.current, { payload, creada: new Date().toISOString(), error: '' }])
    },
    [setCola],
  )

  const enviarCola = useCallback(async () => {
    if (enviando.current || !leer('ilux_user', null)) return 0
    enviando.current = true
    let enviadas = 0
    try {
      for (const item of [...colaRef.current]) {
        try {
          await api.post('/remisiones/guardar/', item.payload)
          setCola(colaRef.current.filter((x) => x.payload.id !== item.payload.id))
          enviadas += 1
        } catch (e) {
          if (e.sinConexion || e.status === 401) break
          setCola(colaRef.current.map((x) => (x.payload.id === item.payload.id ? { ...x, error: e.message } : x)))
        }
      }
    } finally {
      enviando.current = false
    }
    if (enviadas) {
      setVersion((v) => v + 1)
      avisar(`${enviadas} remisión(es) enviada(s) al servidor.`)
    }
    return enviadas
  }, [avisar, setCola])

  const descartarCola = useCallback((id) => setCola(colaRef.current.filter((x) => x.payload.id !== id)), [setCola])

  useEffect(() => {
    if (!user || !online || !cola.length) return
    enviarCola()
    const t = setInterval(enviarCola, 30000)
    return () => clearInterval(t)
  }, [user, online, cola.length, enviarCola])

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
