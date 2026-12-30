# Manual del administrador

Configuras la empresa, creas usuarios y mantienes el catálogo. Todo esto necesita señal. Lo técnico (servidor, respaldos, claves) está en el [manual técnico](tecnico.md).

Para dejar el sistema listo por primera vez, sigue la [guía de carga inicial](../operacion/carga-inicial.md).

## Entrar

Escribe tu usuario y tu contraseña y toca **Ingresar**. La primera vez usas una clave temporal y la app te pide crear la tuya: 10 caracteres o más, que no sean solo números. Puede llevar tu nombre, pero no ser solo tu nombre o tu usuario. Con 5 intentos fallidos el usuario se bloquea 15 minutos.

Todo lo de abajo está en **Gestión**. Si a la empresa le falta el nombre o el logo, al entrar sale un aviso con el enlace para ponerlos.

## Usuarios

![Pestaña Usuarios con el formulario para crear uno](img/adm_usuarios.png)

**Crear:** escribe el nombre, los apellidos, el usuario (por ejemplo, `ana.perez`) y el perfil. Sale una ventana con la **clave temporal, que no se vuelve a mostrar**: anótala o cópiala y toca **Ya la anoté**. Entrégala por un medio seguro. La **cédula** es opcional: déjala vacía mientras la empresa no defina que se use.

![Ventana con la clave temporal del usuario nuevo, con los botones Copiar y Ya la anoté](img/adm_clave.png)

| Perfil | Qué puede hacer |
|---|---|
| Operativo / Ingeniería | Pedir y recibir |
| Almacén | Preparar, generar y despachar |
| Líder de servicios | Revisar, aprobar, firmar, y gestionar catálogo, proyectos y usuarios |
| Director operativo | Firmar, consultar y ver el tablero |
| Administrador | Configurar todo. No firma autorizaciones |

| Botón | Para qué |
|---|---|
| **Restablecer clave** | La olvidó o se bloqueó. Primero pregunta; después sale otra clave temporal en una ventana. Su sesión se cierra |
| **Desactivar** | Se retiró o perdió el celular. Su sesión se cierra en el acto. **Hazlo el mismo día** |
| **Editar** | Cambiar el nombre, la cédula o el perfil, justo debajo de su fila. Si cambias el perfil, tendrá que entrar de nuevo |
| **Eliminar** | Solo si se creó por error y nunca entró |

Ten **dos administradores**. Si solo hay uno y pierde la clave, hay que pedir ayuda técnica.

## Empresa

![Pestaña Empresa con los datos, el color y el logo](img/adm_empresa.png)

Aquí están el nombre, el NIT, el logo, el color, los códigos de los formatos y las opciones del flujo. Toca **Guardar configuración** al terminar.

- **El logo** sale en la app y en todos los documentos nuevos. Los ya emitidos no cambian. **Quitar logo** pregunta antes.
- **Si otra persona guarda mientras escribes,** lo tuyo no se pierde: la pantalla dice qué cambió. Revisa y vuelve a tocar **Guardar configuración**.
- **Fijar el próximo número de remisión:** se usa una vez, para seguir la numeración del papel. **Solo va hacia adelante y no se puede devolver.** Revisa el número antes de tocar **Fijar**.
- **Exportar todos los datos** descarga un Excel con toda la información: solicitudes, remisiones, catálogo, proyectos, usuarios y la bitácora con lo que cambió. No trae firmas, contraseñas ni borradores, que son privados de quien los escribe. No reemplaza los respaldos.

## Catálogo

![Pestaña Catálogo con el importador y el formulario de ítem nuevo](img/adm_catalogo.png)

**Uno por uno:** llena **Nuevo ítem**, elige el tipo y toca **Crear**. Si dejas el grupo vacío, queda en VARIOS.

**Para corregir uno:** búscalo en la lista y toca **Editar**. Puedes cambiar nombre, grupo, unidad y tipo; el código no. Las solicitudes y remisiones ya hechas siguen igual.

**Desde un archivo de Excel o CSV:**

1. Elige el archivo y toca **Revisar archivo**. Todavía no cambia nada.
2. Lee el resumen: cuántos se crean, cuántos cambian, qué grupos son nuevos y qué filas tienen errores.
3. Corrige el archivo si hace falta y repite. Cuando esté bien, confirma.

El código identifica cada elemento: si ya existe, se actualiza. Importar **nunca borra**. La casilla **Archivar los que no vengan en el archivo** esconde los que falten: úsala solo con un catálogo completo.

## Proyectos, clientes y unidades

- Crea primero el cliente y después el proyecto. Al terminar una obra, **archívala**.
- En **Unidades**, marca **¿Admite decimales?** solo si se puede pedir una fracción (metros, kilos). Un tablero no se pide por mitades. La app pregunta antes de cambiar los decimales o de desactivar una unidad. No deja desactivar una que usen ítems activos.

## Bitácora y reportes

![Bitácora con sus filtros](img/adm_bitacora.png)

La **Bitácora** guarda quién hizo qué, cuándo, desde dónde y qué cambió. Nadie la puede modificar ni borrar, tampoco tú. Busca por el número de la solicitud o de la remisión.

**Reportes** descarga el Excel consolidado con los filtros que elijas.

## Cada semana

- Revisa que no haya usuarios activos de personas que ya no trabajan ahí.
- Mira en la bitácora los **bloqueos por intentos fallidos**. Varios del mismo usuario pueden ser alguien probando claves.
- Confirma con el equipo técnico que el respaldo de la semana quedó bien.
