# ADR 0002 — PostgreSQL gestionado en red privada

- Estado: Aceptada · 13 dic 2026 · Decisiones D24, D25 y D26

## Contexto
SQLite no aguanta escrituras simultáneas de 30 o más usuarios e ignora `select_for_update`, que protege los consecutivos. El experto advirtió que una base de datos en un servidor aparte es un segundo servidor atacable.

## Decisión
PostgreSQL gestionado por el proveedor, en la misma red privada que la app y sin acceso público. Conexión con TLS verificado; cifrado en reposo; la app usa un usuario sin privilegios de administrador y las migraciones otro; la bitácora no se puede modificar ni borrar desde la app. Se usa un pool de conexiones dentro de la app (`config/settings/prod.py`), para no pasar de las que da el plan. En desarrollo y en el CI también se usa PostgreSQL (Docker Compose).

Aquí viven los datos, las firmas (tabla aparte) y los PDF oficiales versionados (nunca se sobrescriben). PDF provisionales y Excel se generan cuando se piden. La capa de almacenamiento queda desacoplada para sumar otro servicio después.

## Consecuencias
- Un solo respaldo cubre todo. Respaldo diario con 7 días y punto en el tiempo, copia externa semanal cifrada y prueba de restauración trimestral (D25).
- Hay que medir el tamaño real de firmas y PDF y su crecimiento.

## Cambios
- 24 dic 2026 (AUD-71): el pool pasa del servicio a la app. Los dos evitan agotar las conexiones, pero el del servicio obliga a cifrar y autenticar una conexión nueva en cada petición, y eso gasta la CPU de la máquina contratada. El de la app las reutiliza, no hay que crearlo a mano en el panel y se prueba en el CI.

## Descartado
- SQLite en producción.
- Base instalada por nosotros en un VPS: choca con la autogestión.
- Guardar archivos en el disco de App Platform: es efímero.
