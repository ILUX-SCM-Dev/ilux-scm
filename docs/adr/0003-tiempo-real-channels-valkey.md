# ADR 0003 — Tiempo real con Django Channels y Valkey

- Estado: Aceptada · 13 dic 2026 · Decisión D22

## Contexto
El experto pidió que avisos y cambios de estado se vean al instante, sin recargar.

## Decisión
WebSockets con Django Channels y Valkey (compatible con Redis) como capa entre procesos. La API REST es la fuente de verdad; el WebSocket solo avisa:

1. Al iniciar sesión, la PWA abre `wss://`; el servidor revisa la sesión y el origen antes de aceptar.
2. La conexión se suscribe a grupos: el usuario, su perfil y la pantalla abierta.
3. La capa de servicios guarda en PostgreSQL y después publica el evento por Valkey.
4. El navegador recibe el tipo de evento y un identificador, y pide el detalle a la API, que vuelve a revisar permisos.
5. Si la señal se cae, la PWA reconecta con esperas crecientes y pide los avisos perdidos.

Cada aviso queda en una tabla de notificaciones. Al cerrar sesión o desactivar un usuario se cierran sus conexiones. Por el canal no viajan datos sensibles.

## Consecuencias
- Hay que pasar de waitress (WSGI) a un servidor ASGI.
- Un servicio más (Valkey) en local, en el CI y en producción.

## Descartado
- Recargar cada cierto tiempo (polling): más carga y avisos tardíos.
