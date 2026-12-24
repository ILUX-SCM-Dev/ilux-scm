# #53 · Excel consolidado con filtros (§11.2)

Fuentes: requerimientos §11.2, D11, D25, RN8, RN9 y la matriz de `diseno/03-permisos.md` («Excel consolidado»).
Respuestas del equipo (22 dic): las solicitudes cuentan por su fecha de creación y las remisiones por su fecha de generación; el número de servicio es el que escribe quien solicita (`Solicitud.numero_servicio`, P10 sigue abierta con ILUX); el libro trae hojas de detalle por material.

## Contenido

**Dado** solicitudes y remisiones en el sistema
**Cuando** un perfil Almacén, Líder, Director o Administrador descarga el Excel consolidado
**Entonces** se arma en ese momento y no se guarda (D25)
**Y** trae las hojas Filtros, Solicitudes, Elementos de solicitudes, Remisiones y Elementos de remisiones, cada una con su tabla de Excel desde la fila 1
**Y** no trae precios ni existencias
**Y** las solicitudes son las que ese perfil ve en pantalla, sin borradores; las remisiones son las generadas
**Y** los elementos de cada remisión salen de la foto de su versión vigente (RN9), con E, R, P y novedad; R solo si esa versión es la firmada (RN8)
**Y** lo histórico sale de las fotos, igual que en los documentos (RN9, AUD-59, #185): una solicitud firmada, de lo que se firmó; una remisión, de lo que se emitió. Proyecto, cliente, solicitante, quien entregó, materiales y unidades no cambian porque después cambie el catálogo o el nombre de la persona
**Y** lo que no tiene foto (sin firmar, o anterior a que se guardara) usa los datos de hoy, y la última columna, «Origen de los datos», lo dice. El estado siempre es el de hoy
**Y** «Recibida por» es el nombre con que se firmó la recepción (AUD-52, #186); si es anterior a que se guardara, el de hoy seguido de «(nombre actual)»
**Y** la hoja Filtros dice quién lo generó, cuándo, con qué filtros y cuántas solicitudes y remisiones hay.

## Filtros

**Dado** el formulario de Reportes
**Cuando** se llenan uno o varios filtros (fechas, proyecto, cliente, solicitante, receptor, conductor, número de servicio, estado, materiales)
**Entonces** cada hoja trae solo lo que cumple todos
**Y** conductor y receptor, que son de la remisión, dejan las solicitudes que tienen una remisión así; si van los dos, los cumple la misma remisión (AUD-55, #183)
**Y** un estado de solicitud filtra la hoja de solicitudes y un estado de remisión la de remisiones
**Y** los materiales dejan las solicitudes y remisiones que tengan alguno, y en las hojas de elementos solo esos materiales.

**Cuando** un filtro no vale (estado desconocido, fecha final antes de la inicial, número mal escrito)
**Entonces** el servidor responde 400 con un mensaje claro y la pantalla lo muestra.

**Cuando** hay más de 5.000 solicitudes o remisiones
**Entonces** se muestran las primeras 5.000 y la hoja Filtros pide acotar los filtros.

**Cuando** una hoja de elementos pasaría de 25.000 filas (AUD-57, #189; mediciones en `docs/operacion/rendimiento.md`)
**Entonces** se detiene antes de la solicitud o remisión que no cabe completa: ninguna sale a medias
**Y** la hoja Filtros dice desde cuál faltan
**Y** la pantalla avisa que el Excel no trae todo, sin borrar los filtros.

## Permisos, bitácora y conexión

- Un Operativo recibe 403 y no ve «Reportes» en el menú.
- Cada descarga queda en la bitácora («Generó · Excel consolidado») con los filtros usados.
- Sin señal, la pantalla dice «Esta pantalla requiere conexión» (D11).
