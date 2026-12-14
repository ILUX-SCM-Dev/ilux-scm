# Decisiones de arquitectura (ADR)

Una página por decisión de arquitectura: el contexto, lo que se decidió, sus consecuencias y lo que se descartó. Sirve para la autogestión y para quien herede el código (D27).

| ADR | Decisión | Estado |
|---|---|---|
| [0001](0001-monolito-modular.md) | Monolito modular en Django ASGI | Aceptada |
| [0002](0002-postgresql-gestionado.md) | PostgreSQL gestionado en red privada | Aceptada |
| [0003](0003-tiempo-real-channels-valkey.md) | Tiempo real con Django Channels y Valkey | Aceptada |
| [0004](0004-una-instalacion-por-cliente.md) | Una instalación por cliente (single-tenant) | Aceptada |
| [0005](0005-digitalocean-app-platform.md) | DigitalOcean App Platform | Aceptada |
| [0006](0006-sin-conexion-operativo.md) | Sin conexión operativo | Propuesta (falta ILUX) |

Para una decisión nueva: copiar el formato, número siguiente, y enlazarla en esta tabla y en `docs/decisiones.md`.
