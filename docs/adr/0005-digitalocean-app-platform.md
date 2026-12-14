# ADR 0005 — DigitalOcean App Platform

- Estado: Aceptada · 13 dic 2026 · Decisión D24

## Contexto
El SCM necesita WebSockets que duren toda la jornada, PostgreSQL separado y sin acceso público, Valkey, respaldos diarios y la menor administración posible (D19). El experto sugirió Vercel o Hostinger.

## Decisión
DigitalOcean: App Platform (1 GiB) para la app, PostgreSQL gestionado y Valkey gestionado, en la misma red privada, región Nueva York; copia externa semanal en otro proveedor. Cuentas a nombre de la empresa y pagadas por ella; el equipo entra como miembro. Entorno de pruebas con una base de desarrollo. Despliegue desde GitHub con aprobación y opción de volver atrás. Monitoreo con DigitalOcean Uptime y Sentry.

## Consecuencias
- El proveedor parchea el sistema operativo y gestiona certificados y protección DDoS.
- Pasar a 2 GiB solo si la prueba de carga lo pide y con aprobación de la empresa.

## Descartado
- Vercel: cada WebSocket se corta al llegar a la duración máxima de la función y suma proveedores para base de datos y Redis.
- Hostinger VPS: barato, pero autogestionado y con respaldos solo semanales.
- AWS Lightsail: alternativa sólida, con más trabajo de servidor.
- Render: buena opción, pero la más cara.
