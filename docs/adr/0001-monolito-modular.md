# ADR 0001 — Monolito modular en Django ASGI

- Estado: Aceptada · 13 dic 2026 · Decisión D23

## Contexto
De 30 a 50 usuarios a la vez (D18), tres desarrolladores y prioridad en seguridad, estabilidad y autogestión (D19). El prototipo es una sola app Django (WSGI con waitress) que sirve la API y la PWA.

## Decisión
Una sola aplicación Django, servida en ASGI (Uvicorn o Daphne), que entrega la API REST (DRF), los WebSockets (Channels) y la PWA de React. Se divide en módulos (apps de Django) con las mismas capas:

1. Modelos: tablas y restricciones.
2. Servicios: reglas de negocio y cambios de estado. Es la única capa que modifica datos y revisa permisos de negocio.
3. API y tiempo real: DRF y consumidores de Channels; validan, revisan permisos y llaman a los servicios.
4. PWA: pantallas de React por funcionalidad, con la copia local para trabajar sin señal.

Módulos: `cuentas`, `configuracion`, `catalogo`, `proyectos`, `solicitudes`, `remisiones`, `recepcion`, `notificaciones`, `auditoria`, `reportes`, `sincronizacion`.

## Consecuencias
- Un solo servicio que desplegar, vigilar y parchar; menos superficie de ataque.
- Las reglas viven en un solo lugar (servicios), con pruebas; la meta propuesta es 80 % de cobertura ahí.
- Si algo crece (por ejemplo PDF y Excel), se puede sacar a un proceso aparte sin rehacer todo.

## Descartado
- Microservicios: más costo, más puntos de falla y más superficie de ataque para este tamaño.
