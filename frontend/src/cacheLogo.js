// AUD-92: el service worker guarda el logo para que salga sin señal. La dirección lleva la huella de la imagen: si el logo
// cambia, cambia la dirección, y con una sola entrada solo queda el vigente. Es público (sale en el inicio de sesión), así
// que no se borra al salir, a diferencia de los datos de trabajo (D11)
export const CACHE_LOGO = {
  urlPattern: /\/api\/configuracion\/logo\/\?v=\w+$/,
  handler: 'CacheFirst',
  options: {
    cacheName: 'logo-empresa',
    cacheableResponse: { statuses: [200] }, // un 429 o un 404 no se guardan
    expiration: { maxEntries: 1 },
  },
}

// La primera vez, el logo se pide antes de que el service worker esté listo: se vuelve a pedir cuando toma el control
export function guardarLogoAlInstalar(url) {
  const sw = navigator.serviceWorker
  if (!url || !sw || sw.controller) return () => {}
  const pedir = () => fetch(url).catch(() => {})
  sw.addEventListener('controllerchange', pedir, { once: true })
  return () => sw.removeEventListener('controllerchange', pedir)
}
