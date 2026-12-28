# SCM – Sistema de Control de Materiales

Aplicación web (PWA) para **ILUX Ingeniería S.A.S.**, su primer cliente. El flujo va desde la solicitud de materiales en obra hasta la recepción con QR y firma:

1. Solicitud en obra.
2. Revisión y firma de la líder de servicios.
3. Almacén y remisiones.
4. Despacho.
5. Recepción con QR y firma en el celular.

Funciona sin señal dentro del alcance de D11 y avisa en vivo.

Proyecto de Sistemas de Información (EAFIT, 2026-2). **La V1 está construida y probada en local.** Para producción falta lo que depende de ILUX: cuentas, dominio, catálogo y pruebas de aceptación ([lista completa](docs/entrega/pendientes-ilux.md)).

| Buscas… | Está en |
|---|---|
| Cómo se usa | [Manuales por perfil](docs/manuales/README.md) |
| Qué hace, qué no y en qué estado va | [PRD](docs/PRD.md) |
| Cómo se instala, se respalda y se mantiene | [Manual técnico](docs/manuales/tecnico.md) |
| Todo lo demás | [Índice de la documentación](docs/README.md) |

| Capa | Tecnología |
|---|---|
| Servidor | Django 6 + Django REST Framework, ASGI (Uvicorn / Daphne) con Django Channels |
| Datos | PostgreSQL 17 · Valkey 8 (caché, bloqueo de intentos y avisos en vivo) |
| Cliente | React 18 + Vite (PWA instalable, IndexedDB para trabajar sin señal) |
| Producción | Docker (una imagen) en DigitalOcean App Platform (D24; [guía](docs/operacion/despliegue.md)) |

## Estructura

```
backend/            Django (manage.py, requirements*.txt, iniciar.* y demo_https.*)
  config/           Ajustes por entorno (settings/base, dev, test, prod), rutas, ASGI y /api/salud/
  cuentas/          Sesión con cookie, CSRF, bloqueo por intentos, perfiles y permisos (permisos.py), usuarios
  configuracion/    Empresa (nombre, logo, formato, opciones del flujo), unidades y consecutivos
  catalogo/         Materiales del catálogo e importador Excel/CSV
  proyectos/        Clientes y proyectos
  solicitudes/      Solicitud, revisión, firmas de autorización, historial, PDF y Excel
  remisiones/       Despacho y remisiones con versiones (despacho.py), PDF OP-I-F-01 y Excel.
                    Conserva las tablas y tres rutas del prototipo para la fase 2, sin pantalla (docs/diseno/01)
  recepcion/        Recepción con QR, novedades y firma
  notificaciones/   Avisos guardados y en vivo por WebSocket (/ws/avisos/)
  auditoria/        Bitácora: solo se agrega (#21)
  sincronizacion/   Idempotencia de la cola sin conexión y paquete para el celular
  reportes/         Excel consolidado (#53), exportación completa (#67) y documentos de ejemplo
  data/             Catálogo real de ILUX (no va en git)
frontend/           React + Vite (PWA). src/paginas, src/solicitudes, src/despacho, src/recepcion,
                    src/sinconexion (IndexedDB y cola), src/vivo (avisos); src/componentes/campos (#24)
docs/               PRD, decisiones, diseño, ADR, manuales, operación, aceptación, entrega y flujo de trabajo
scripts/            Respaldos y restauración (operacion/) y prueba de carga (carga/)
CLAUDE.md           Reglas para trabajar con Claude Code (y para cualquiera que programe)
docker-compose.yml  PostgreSQL y Valkey para desarrollo
Dockerfile          Imagen de producción (compila el front y sirve todo con Uvicorn)
```

## Arrancar en local

Necesitas **Python 3.12**, **Node 22** y **Docker** (Docker Desktop abierto en Windows).

**Windows:** `backend\iniciar.bat` · **Linux / macOS:** `backend/iniciar.sh`

El script hace todo esto:
- Crea el entorno virtual e instala las dependencias.
- Levanta PostgreSQL y Valkey con Docker Compose.
- Compila el front si cambió desde la última vez (`frontend/scripts/compilar-si-cambio.mjs`). Después de un `git pull`, volver a correr el script basta para ver los cambios del front.
- Migra la base y carga datos de demostración.
- Abre la app en **http://localhost:8000** con un usuario de demo por perfil (#19), todos con la clave `Ilux2026*`: `admin`, `almacen`, `lider`, `director` y `operativo`. Cámbialas con `python manage.py changepassword <usuario>`.

Qué puede hacer cada perfil: `backend/cuentas/permisos.py` (la matriz completa está en `docs/diseno/03-permisos.md`).

Paso a paso, por si el script falla:

```bash
docker compose up -d --wait               # en la raíz del repo
cd backend
python -m venv venv
source venv/bin/activate                  # Windows: venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
python manage.py migrate
python manage.py cargar_demo
python manage.py runserver                # http://localhost:8000 (también sirve WebSockets)
```

**Catálogo de ILUX:** no está en el repositorio (es información de la empresa y el repo es público). Copia `BASE_DE_DATOS_MATERIAL.xls` en `backend/data/` antes de `cargar_demo`. Si no está, la app arranca con el catálogo vacío y se puede importar después:

```bash
python manage.py importar_catalogo data/BASE_DE_DATOS_MATERIAL.xls
```

**Nombre y logo de la empresa:** tampoco están en el repositorio. Para que la demo no salga como «Mi empresa» cada vez que se recrea la base, guarda en `backend/data/` estos dos archivos antes de `cargar_demo`:

- `empresa.json`: los datos, con la forma de [`docs/operacion/ejemplos/empresa.json`](docs/operacion/ejemplos/empresa.json).
- `logo.png`: el logo, de hasta 512 KB.

`cargar_demo` los usa solo si la empresa no tiene nombre ni logo: nunca cambia lo que ya se configuró. Para ponerlos en cualquier otro momento:

```bash
python manage.py configurar_empresa data/empresa.json --logo data/logo.png --usuario admin
```

### Front en modo desarrollo

```bash
cd frontend
npm ci
npm run dev          # http://localhost:5173, con proxy a Django (:8000) para /api y /ws
npm run dev:https    # https://IP-DEL-PC:5173 para probar la cámara desde el celular (misma red)
npm run build        # compila a frontend/dist, que Django sirve en "/"
```

Con `npm run dev` está la vitrina de los campos de formulario en `/componentes` (no existe en el build de producción).

### Demo por HTTPS desde cualquier celular

1. Ejecuta `backend/demo_https.bat` (o `.sh`). Pide claves nuevas para los usuarios de demo.
2. En otra terminal: `cloudflared tunnel --url http://localhost:8000`.
3. Abre en el celular la dirección `https://….trycloudflare.com` que aparece.
4. Cierra el túnel al terminar.

## Pruebas y revisiones (lo mismo que corre el CI)

```bash
# backend/ (con docker compose arriba)
ruff format --check . && ruff check .
python manage.py makemigrations --check --dry-run --settings=config.settings.test
coverage run manage.py test --settings=config.settings.test && coverage report
pip-audit -r requirements.txt --ignore-vuln CVE-2026-137940   # el mismo CVE que ignora el CI (ci.yml dice por qué)

# frontend/
npm run format:check && npm run lint && npm test && npm run build
npm audit --omit=dev --audit-level=high
```

Arreglar el formato: `ruff format .` en `backend/` y `npm run format` en `frontend/`.

El commit que aplicó ese formato a todo el código (#64) está en [`.git-blame-ignore-revs`](.git-blame-ignore-revs). Para que `git blame` muestre al autor real de cada línea y no ese commit, ejecuta una vez:

```bash
git config blame.ignoreRevsFile .git-blame-ignore-revs
```

GitHub lo aplica solo en la vista de *blame*.

## Cómo trabajamos

- Punto de entrada, alcance y estado actual: [`docs/PRD.md`](docs/PRD.md). Reglas para programar (personas o Claude Code): [`CLAUDE.md`](CLAUDE.md).
- Flujo con ramas, PR y CI, revisión y definición de terminado: [`docs/flujo-de-trabajo.md`](docs/flujo-de-trabajo.md).
- Qué hace la V1 y el roadmap: [`docs/requerimientos-v1.md`](docs/requerimientos-v1.md).
- Decisiones D1–D31 y preguntas a ILUX (P1–P12): [`docs/decisiones.md`](docs/decisiones.md).
- Diseño (modelo de datos, estados, permisos, API, eventos, sin conexión): [`docs/diseno/`](docs/diseno/README.md).
- Arquitectura: [`docs/adr/`](docs/adr/README.md).
- Diseño visual del front (marca, colores, accesibilidad): [`frontend/DISENO.md`](frontend/DISENO.md).

**Nada propio de ILUX va en el repositorio mientras sea público:** ni el catálogo real, ni datos de empleados, ni firmas, ni precios (D20, T1).
