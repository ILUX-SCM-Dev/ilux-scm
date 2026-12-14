# ADR 0004 — Una instalación por cliente (single-tenant)

- Estado: Aceptada · 13 dic 2026 · Decisión D20

## Contexto
Un software para unas 30 personas no es rentable solo; debe poder venderse a otras empresas. ILUX es el primer cliente.

## Decisión
Cada empresa tiene su propia app y su propia base de datos. Nada propio de ILUX va escrito en el código: nombre, logo, colores, datos del formato, prefijos de consecutivos, unidades y opciones del flujo (aprobación del cliente con la casilla Cotización, remisión manual, tiempo de sesión) salen de la configuración. La infraestructura queda como código (Dockerfile y especificación de la app) para montar un cliente nuevo en horas.

## Consecuencias
- Más simple y más seguro que mezclar clientes en una base.
- Cada cliente nuevo es una instalación más que mantener.
- Hace falta un nombre propio para el producto (T2).

## Descartado
- Multiempresa (multi-tenant) en V1: queda abierto para después.
