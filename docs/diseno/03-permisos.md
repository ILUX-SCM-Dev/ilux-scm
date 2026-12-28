# 03 · Permisos

Perfiles (un grupo de Django por usuario, #19): **OPE** Operativo/Ingeniería · **ALM** Almacén · **LID** Líder de servicios · **DIR** Director operativo (Diana) · **ADM** Administrador. No hay perfil Conductor (D15).

Dónde se revisa (las tres capas, como pide la definición de terminado):
1. **Capa de servicios:** la regla de verdad. Cada función recibe el usuario y lanza `PermissionDenied` si no puede.
2. **API:** una clase de permiso por acción (`TienePerfil("LIDER", "ADMIN")`) y el `get_queryset` filtrado por lo que el perfil puede ver.
3. **Pantalla:** oculta botones y rutas. Es comodidad, no seguridad.

`/admin` de Django queda solo para el equipo (D19); ningún perfil de ILUX lo usa.

## Matriz perfil × acción

✓ puede · ◐ solo lo suyo · — no puede

### Solicitudes

| Acción | OPE | ALM | LID | DIR | ADM |
|---|---|---|---|---|---|
| Crear, editar borrador, enviar | ✓ | — | — | — | — |
| Ver | ◐ las suyas | ✓ desde Autorizada, y las canceladas que alcanzaron a estarlo | ✓ | ✓ | ✓ |
| Modificar en revisión, devolver, aprobar revisión | — | — | ✓ | — | — |
| Marcar aprobación del cliente | — | — | ✓ | — | — |
| Firmar autorización (D2) | — | — | ✓ | ✓ | — (Q6) |
| Ver firmas (D1; el administrador por Q6, por confirmar con ILUX) | — | — | ✓ | ✓ | ✓ |
| Cancelar con motivo (Q3) | ◐ antes de autorizar | — | ✓ | — | ✓ |
| PDF y Excel de una solicitud | ◐ | ✓ desde Autorizada | ✓ | ✓ | ✓ |

### Remisiones y recepción

| Acción | OPE | ALM | LID | DIR | ADM |
|---|---|---|---|---|---|
| Ver | ◐ las de sus solicitudes y las que recibió; cualquiera al escanear su QR | ✓ | ✓ | ✓ | ✓ |
| Preparar, generar, despachar | — | ✓ | — | — | — |
| Modificar con versión nueva (D7) | — | ✓ | — | — | — |
| Marcar pendiente de entrega (D29) | — | ✓ | ✓ | — | — |
| Anular | — | ✓ | ✓ | — | ✓ |
| Recibir y firmar (D16, Q5) | ✓ | — | — | — | — |
| PDF de remisión y de recepción | ◐ | ✓ | ✓ | ✓ | ✓ |

### Autogestión (D19)

| Acción | OPE | ALM | LID | DIR | ADM |
|---|---|---|---|---|---|
| Usuarios: crear, desactivar, cambiar perfil, restablecer contraseña | — | — | ✓ salvo perfiles LID y ADM | — | ✓ |
| Proyectos y clientes: crear, editar, archivar (D21) | — | — | ✓ | — | ✓ |
| Catálogo: crear, editar, desactivar (D17) | — | — | ✓ | — | ✓ |
| Catálogo: importar desde Excel | — | — | ✓ | — | ✓ |
| Configuración de la empresa: formato, logo, opciones del flujo, unidades | — | — | — | — | ✓ |
| Número inicial de los consecutivos (D7) | — | — | — | — | ✓ |
| Exportación completa | — | — | — | — | ✓ |
| Historial de una solicitud o remisión (leído de la bitácora, #165) | — | — | ✓ | ✓ | ✓ |
| Bitácora con filtros | — | — | ✓ | ✓ | ✓ |
| Tablero de gestión (D32, `tablero.ver`) | — | — | — | ✓ | — |
| Excel consolidado (§11.2) | — | ✓ | ✓ | ✓ | ✓ |

Notas:
- Nadie puede desactivarse a sí mismo ni quitar el último administrador activo.
- La líder no puede crear ni editar usuarios Líder o Administrador, para que no se suba de perfil ella misma ni a otro; eso lo hace el administrador.
- Los históricos se ven según el perfil (D12): un operativo nunca lista solicitudes ajenas; para encontrar una se busca por número (D1) y la API solo la devuelve si tiene permiso.
- El operativo abre las remisiones de sus solicitudes, y las que recibió, en solo lectura (conductor, estado, PDF y Excel) desde el detalle de la solicitud. No ve preparaciones sin generar ni las ajenas: para él no existen (404). Regla: `remisiones.despacho.visibles` (AUD-106).
- Almacén ve en solo lectura una solicitud cancelada si alcanzó a estar autorizada, porque le llega el aviso; las que nunca le llegaron siguen ocultas (AUD-107).
- Un QR escaneado da acceso de lectura a esa remisión a cualquier OPE con sesión (D16), porque cualquiera puede recibirla (P2).
