/* global process, console */
// Compila el front solo si cambió desde la última compilación (lo usan backend/iniciar.sh e iniciar.bat).
// Antes se compilaba solo si faltaba frontend/dist: después de un `git pull`, Django seguía sirviendo el front
// viejo (por ejemplo, sin el WebSocket de #66) y parecía que los cambios no funcionaban.
//
// Huella = SHA-256 de src/, public/, index.html, vite.config.js, package.json y package-lock.json.
// Se guarda en dist/.huella. `npm ci` se corre solo si falta node_modules o cambió package-lock.json.
import { createHash } from 'node:crypto'
import { execSync } from 'node:child_process'
import { existsSync, readdirSync, readFileSync, statSync, writeFileSync } from 'node:fs'
import { dirname, join, relative } from 'node:path'
import { fileURLToPath } from 'node:url'

const raiz = join(dirname(fileURLToPath(import.meta.url)), '..')
const ENTRADAS = ['src', 'public', 'index.html', 'vite.config.js', 'package.json', 'package-lock.json']

function archivos(ruta) {
  if (!existsSync(ruta)) return []
  if (statSync(ruta).isFile()) return [ruta]
  return readdirSync(ruta)
    .sort()
    .flatMap((n) => archivos(join(ruta, n)))
}

function huella(lista) {
  const h = createHash('sha256')
  for (const f of lista) {
    h.update(relative(raiz, f).replaceAll('\\', '/'))
    h.update(readFileSync(f))
  }
  return h.digest('hex')
}

const correr = (cmd) => execSync(cmd, { cwd: raiz, stdio: 'inherit', shell: true })

const actual = huella(ENTRADAS.flatMap((e) => archivos(join(raiz, e))))
const archivoHuella = join(raiz, 'dist', '.huella')
const anterior = existsSync(archivoHuella) ? readFileSync(archivoHuella, 'utf8').trim() : ''
const forzar = process.argv.includes('--forzar')

if (!forzar && anterior === actual && existsSync(join(raiz, 'dist', 'index.html'))) {
  console.log('Front al día: no hace falta compilar.')
  process.exit(0)
}

const lock = join(raiz, 'package-lock.json')
const lockHuella = join(raiz, 'node_modules', '.lock-huella')
const lockActual = huella([lock])
if (
  !existsSync(join(raiz, 'node_modules')) ||
  !existsSync(lockHuella) ||
  readFileSync(lockHuella, 'utf8') !== lockActual
) {
  console.log('Instalando dependencias del front (npm ci)...')
  correr('npm ci')
  writeFileSync(lockHuella, lockActual)
}
console.log('El front cambió: compilando...')
correr('npm run build')
writeFileSync(archivoHuella, actual)
console.log('Front compilado.')
