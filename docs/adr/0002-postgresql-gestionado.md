# ADR 0002 — PostgreSQL gestionado en red privada

- Estado: Aceptada · 13 dic 2026 · Decisiones D24, D25 y D26

## Contexto
SQLite no aguanta escrituras simultáneas de 30 o más usuarios e ignora `select_for_update`, que protege los consecutivos. El experto advirtió que una base de datos en un servidor aparte es un segundo servidor atacable.

## Decisión
PostgreSQL gestionado por el proveedor, en la misma red privada que la app y sin acceso público. Conexión con TLS verificado; cifrado en reposo; la app usa un usuario sin privilegios de administrador y las migraciones otro; la bitácora no se puede modificar ni borrar desde la app. Se usa el pool de conexiones del servicio. En desarrollo y en el CI también se usa PostgreSQL (Docker Compose).

Aquí viven los datos, las firmas (tabla aparte) y los PDF oficiales versionados (nunca se sobrescriben). PDF provisionales y Excel se generan cuando se piden. La capa de almacenamiento queda desacoplada para sumar otro servicio después.

## Consecuencias
- Un solo respaldo cubre todo. Respaldo diario con 7 días y punto en el tiempo, copia externa semanal cifrada y prueba de restauración trimestral (D25).
- Hay que medir el tamaño real de firmas y PDF y su crecimiento.

## Descartado
- SQLite en producción.
- Base instalada por nosotros en un VPS: choca con la autogestión.
- Guardar archivos en el disco de App Platform: es efímero.
