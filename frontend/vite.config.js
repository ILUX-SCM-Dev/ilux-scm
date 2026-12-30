import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { VitePWA } from 'vite-plugin-pwa'
import basicSsl from '@vitejs/plugin-basic-ssl'
import { CACHE_LOGO } from './src/cacheLogo.js'

// npm run dev        -> http://localhost:5173 (proxy a Django en :8000)
// npm run dev:https  -> https://<ip-del-pc>:5173 (necesario para usar la cámara desde el celular)
export default defineConfig(({ mode }) => ({
  plugins: [
    react(),
    VitePWA({
      registerType: 'autoUpdate',
      includeAssets: ['icon-192.png', 'apple-touch-icon.png'],
      manifest: {
        // Genérico: el nombre de la empresa sale de la configuración dentro de la app (#63, D20)
        name: 'SCM – Control de Materiales',
        short_name: 'SCM',
        description: 'Remisiones digitales de materiales, herramientas y equipos',
        lang: 'es-CO',
        theme_color: '#FFFFFF',
        background_color: '#F3F3F0',
        display: 'standalone',
        start_url: '/',
        icons: [
          { src: 'icon-192.png', sizes: '192x192', type: 'image/png' },
          { src: 'icon-512.png', sizes: '512x512', type: 'image/png' },
          { src: 'icon-maskable-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
        ],
      },
      workbox: {
        navigateFallbackDenylist: [/^\/api/, /^\/admin/, /^\/static/],
        globPatterns: ['**/*.{js,css,html,png,svg,woff2,webmanifest}'],
        runtimeCaching: [CACHE_LOGO],
      },
    }),
    mode === 'https' ? basicSsl() : null,
  ].filter(Boolean),
  // Pruebas del front con Vitest (#24): npm test
  test: {
    environment: 'jsdom',
    setupFiles: './src/pruebas/setup.js',
    include: ['src/**/*.test.{js,jsx}'],
  },
  server: {
    port: 5173,
    // xfwd: avisa a Django si la conexión original era HTTPS (npm run dev:https desde el celular); sin esto,
    // la protección CSRF rechaza el inicio de sesión porque el origen https:// no coincide con http://
    proxy: {
      '/api': { target: 'http://127.0.0.1:8000', xfwd: true },
      '/admin': { target: 'http://127.0.0.1:8000', xfwd: true },
      '/static': { target: 'http://127.0.0.1:8000', xfwd: true },
      // Avisos en vivo (WebSocket, #61)
      '/ws': { target: 'ws://127.0.0.1:8000', ws: true, xfwd: true },
    },
  },
}))
