# CLAUDE.md — SCM (Sistema de Control de Materiales y Remisiones Digitales)

Producto configurable para empresas de servicios en obra. **ILUX Ingeniería S.A.S. (Medellín) es el primer cliente.**
Proyecto de Sistemas de Información (EAFIT, 2026-2) construido por Miguel Angel Jimenez, Samuel Valencia y Matías Zapata.
Repo público: https://github.com/ILUX-SCM-Dev/ilux-scm. Todo lo que dice el equipo, el código y la interfaz va **en español de Colombia**.

## Qué lees antes de tocar nada
1. `docs/PRD.md` (qué construimos, qué quedó fuera y el estado actual).
2. `docs/decisiones.md` (D1–D31 y preguntas P1–P12; si algo choca, **gana la decisión**, y cualquier cambio de regla lo aprueba ILUX antes de programarlo).
3. `docs/diseno/` (modelo de datos, estados, permisos, API y eventos, sin conexión, dónde vive cada dato) y `docs/adr/`.
4. `docs/flujo-de-trabajo.md` (ramas, PR, definición de terminado).
5. `docs/entrega/pendientes-ilux.md`: lo que ILUX no ha decidido. No lo resuelvas por tu cuenta.

Si el PRD o las decisiones no dicen algo, **pregunta antes de decidir**. Nunca lo inventes.

## Stack (no se cambia sin decisión nueva)
- Backend: Django 6 + DRF, ASGI (Uvicorn / Daphne) con Django Channels. PostgreSQL 17, Valkey 8. Sesión con cookie HttpOnly + CSRF, Argon2. Python 3.12.
- Frontend: React 18 + Vite (PWA), react-router-dom 7, IndexedDB (`idb`) para trabajar sin señal. Node 22, npm. JavaScript.
- PDF con ReportLab; Excel con openpyxl.
- Producción: una imagen Docker en DigitalOcean App Platform (guía en `docs/operacion/despliegue.md`; falta la cuenta de ILUX). Monorepo: `backend/` y `frontend/`.

## Comandos
```bash
docker compose up -d --wait                       # PostgreSQL y Valkey (raíz del repo)
# Windows: backend\iniciar.bat   ·   Linux/macOS: backend/iniciar.sh   (crea venv, migra y carga la demo)
cd backend && python manage.py runserver          # http://localhost:8000 (API, WebSockets y front compilado)
cd frontend && npm ci && npm run dev              # http://localhost:5173 con proxy a Django
```
Antes de cada commit (arregla el formato y revisa lo mismo que el CI, `.github/workflows/ci.yml`):
```bash
cd backend && ruff format . && ruff check . --fix
python manage.py makemigrations --check --dry-run --settings=config.settings.test
python manage.py test --settings=config.settings.test         # una app: ... test remisiones --settings=config.settings.test
pip-audit -r requirements.txt --ignore-vuln CVE-2026-137940   # el mismo CVE que ignora el CI (ci.yml dice por qué)
cd ../frontend && npm run format && npm run lint && npm test && npm run build
npm audit --omit=dev --audit-level=high
```
El CI además corre `check --deploy` con la configuración de producción (necesita `DATABASE_URL` y las variables de `ci.yml`) y construye la imagen Docker.
Usuarios de demo (clave solo local): `admin`, `almacen`, `lider`, `director`, `operativo`.

## Reglas que no se negocian
1. **Una regla de negocio vive solo en la capa de servicios** (no en la vista, ni en el serializer, ni en el front). El front solo muestra y pide.
2. **Permisos por perfil** en `backend/cuentas/permisos.py` (matriz en `docs/diseno/03-permisos.md`). Se revisan en servicio, API y pantalla.
3. **Nada propio de ILUX en el código:** nombre, logo, colores, prefijos, formato del documento y unidades salen de la configuración (D20). Nada de precios, cédulas, firmas ni catálogo real en el repo (es público).
4. **La solicitud original no se toca** al preparar el despacho; el despacho se arma aparte (D5). La **remisión se versiona** al modificarla: la versión anterior y su firma quedan intactas (D7). Los números **no se reutilizan** (D7, D9).
5. **Concurrencia e idempotencia:** toda acción sobre algo que ya existe exige la `version` vista (409 si cambió; catálogo y usuarios aún no la tienen, ver `docs/diseno/04`) y bloquea filas con `select_for_update` donde dos personas puedan chocar. Las que pueden ir en la cola sin conexión (crear, editar y mover solicitudes; recibir) llevan además `@idempotente` (cabecera `Idempotency-Key`, `docs/diseno/04-api-y-eventos.md`). Consecutivos con `configuracion.Consecutivo`.
6. **Sin conexión (D11, ADR 0006):** solo lo operativo (crear y editar solicitudes, escanear QR de remisiones guardadas, confirmar elementos, novedades y firma). Autorizaciones, administración y despacho piden conexión y la pantalla lo avisa. La copia local se borra al cerrar sesión.
7. **Avisos en vivo (D22):** el WebSocket solo avisa (tipo de evento e identificador); la fuente de verdad es la API. Cada aviso queda guardado.
8. **Bitácora solo-agregar** (`auditoria.registrar()`): todo cambio de datos, firma, anulación y cambio de estado se registra; la app nunca actualiza ni borra bitácora.
9. **Documentos:** el PDF oficial sale de la **foto** (`contenido`) de la versión generada, no del catálogo de hoy; firmas y PDF oficiales en PostgreSQL (D25). Cada hoja dice de qué documento es y su página.
10. **Seguridad (D26):** nunca guardar secretos en el repo; `check --deploy` en el CI; dependencias sin vulnerabilidades (pip-audit, npm audit).
11. **No hay inventario, existencias ni precios en el SCM** (requerimientos §1–3), salvo cambio de alcance aprobado por ILUX.

## Cómo trabajamos
- Issue → rama `tipo/N-descripcion` (`feat/`, `fix/`, `docs/`, `chore/`, `test/`) → PR con `Closes #N` (en inglés) → CI en verde → **Squash and merge**. **Nunca push directo a `main`.**
- La revisión es el CI más la revisión humana en los casos que la piden (`docs/flujo-de-trabajo.md` §3). Todo cambio entra por PR; no se pasan cambios por fuera del repositorio.
- Un issue = una rama = un PR de **corte vertical** (backend + pantalla + pruebas). Si pasa de unas 400 líneas, se divide.
- Commits con prefijo (`feat:`, `fix:`, `docs:`, `test:`, `chore:`). Si Claude hace el commit, lleva las líneas de atribución que pida el entorno.
- **Plan primero:** antes de escribir código, muestra el plan (archivos, modelos, transiciones, pruebas, preguntas) y espera el visto bueno.
- Una tarea por sesión. Si descubres otro problema, abre un issue aparte; no lo mezcles.
- Los textos de la interfaz son en español claro, orientados a la persona (no al sistema).

## Definición de terminado
- Pruebas nuevas y las existentes en verde (backend y front); ruff, Prettier, ESLint (0 avisos) y build limpios; `makemigrations --check` sin cambios.
- Cada corrección o regla nueva tiene una prueba que **falla sin ella**.
- Permisos revisados en servicio, API y pantalla; cambios de datos en la bitácora; los cambios de estado publican su aviso en vivo.
- Si está dentro de D11, funciona sin señal; si no, la pantalla avisa que requiere conexión.
- Se revisó en el navegador a 360 px y a escritorio, sin desborde horizontal ni errores en consola.
- Se actualizaron `docs/` si cambió una regla o un contrato. Se anotaron las horas reales en el Project.

## Lo que está fuera de la V1
Inventario, existencias y saldos; precios y pagos; integración con SAG; acceso del conductor (es un texto en la remisión); multiempresa; segundo factor de autenticación; cierre por inactividad; Spaces; el Contrato y lo comercial (no van en este repo).
