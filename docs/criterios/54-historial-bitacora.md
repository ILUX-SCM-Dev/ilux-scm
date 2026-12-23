# #54 · Historial de una solicitud o remisión y bitácora con filtros (§12)

Fuentes: requerimientos §12, D12, D19, D26, D31 y la matriz de `diseno/03-permisos.md` («Bitácora con filtros»). El #54 se divide en #165 (historial) y #166 (bitácora con filtros).
Respuestas del equipo (23 dic): el historial de un documento y la bitácora con filtros los ven Líder, Director y Administrador (`bitacora.ver`); el historial de la solicitud no mezcla los eventos de sus remisiones; consultar la bitácora no queda registrado en ella.

## Parte 1 · Historial de una solicitud o remisión (#165)

**Dado** una remisión preparada, generada, despachada y recibida
**Cuando** la Líder, el Director o el Administrador abre su detalle con conexión
**Entonces** ve «Cambios registrados» con cada paso, del más viejo al más nuevo: quién, cuándo, qué hizo y el motivo si lo hubo
**Y** cada paso que cambió algo dice el valor anterior y el nuevo (estado, conductor, versión, elementos), no solo «Modificó»
**Y** trae lo de su recepción, también el soporte armado después de la firma
**Y** no trae lo de otra remisión ni los cambios de estado de su solicitud (cada documento muestra el suyo)
**Y** no muestra IP ni dispositivo (eso es de la bitácora general).

**Dado** la misma remisión
**Cuando** la abre Almacén, o un Operativo pide su historial a la API
**Entonces** la pantalla no pide el historial y la API responde 404 (no revela que existe).

**Dado** una solicitud enviada
**Cuando** la Líder, el Director o el Administrador abre su detalle
**Entonces** ve su historial como antes del #165, y ahora también con el antes y el después de los cambios de estado.

**Dado** un registro que guardó una lista (los elementos de una remisión generada, las novedades, lo que quedó pendiente)
**Cuando** se muestra en el historial
**Entonces** se lee como lista, no como «antes → después», aunque tenga dos elementos
**Y** lo que se creó o se eliminó (la foto completa) se muestra plegado en «Ver lo que quedó registrado».

**Dado** el detalle abierto sin señal
**Cuando** la persona tiene permiso de bitácora
**Entonces** la pantalla dice «Sin conexión: el historial necesita señal.» y no pide nada (fuera de D11).

**Dado** cualquier consulta del historial
**Cuando** responde
**Entonces** la bitácora no cambia (consultar no se registra)
**Y** la regla de quién consulta vive en la capa de servicios (`auditoria.consulta`): un perfil sin `bitacora.ver` recibe `PermissionDenied` aunque llame al servicio directo.

## Parte 2 · Bitácora general con filtros (#166)

Respuestas del equipo (23 dic): inicios de sesión, intentos fallidos, bloqueos y exportaciones, con su IP, los ven los tres perfiles de la matriz, sin excepciones (D26 pide registrarlos para detectar ataques); la bitácora tiene entrada propia en el menú; el Excel de la bitácora queda fuera.

**Dado** registros en la bitácora
**Cuando** la Líder, el Director o el Administrador abre «Bitácora» con conexión
**Entonces** ve los registros del más nuevo al más viejo, de a 50, con «Cargar más» y sin repetir ninguno
**Y** cada uno dice qué se hizo, quién, cuándo (y la hora del celular si se hizo sin señal), el tipo, el objeto (enlazado si es una solicitud o una remisión), el motivo, los cambios plegados, la IP y el dispositivo
**Y** la cédula de un usuario sale enmascarada (••••1234, D31).

**Dado** el formulario de filtros
**Cuando** se elige persona, acción, tipo, texto, desde o hasta, solos o combinados
**Entonces** la lista se vuelve a pedir con esos filtros y «Limpiar filtros» vuelve a la bitácora completa
**Y** las fechas son días de Colombia: lo que pasó a las 11:30 p. m. cuenta en ese día y no en el siguiente
**Y** «Persona» incluye a quienes ya están desactivados, marcados así, y solo a quienes aparecen en la bitácora
**Y** «Tipo» incluye «Sesión y sistema» para lo que no tiene objeto (inicios de sesión, intentos fallidos, bloqueos, exportaciones).

**Dado** un filtro que no vale (acción o tipo desconocidos, persona que no es un número, «Hasta» antes de «Desde»)
**Cuando** se consulta
**Entonces** la API responde 400 `validacion` con el error en ese campo, y la pantalla lo muestra en el campo.

**Dado** un perfil Almacén u Operativo
**Cuando** pide la bitácora o sus opciones
**Entonces** no ve la entrada en el menú, la API responde 403 y el servicio lanza `PermissionDenied`.

**Dado** cualquier consulta de la bitácora
**Cuando** responde
**Entonces** la bitácora no cambia: consultar no se registra y la API no acepta escribir (405).

**Dado** la pantalla sin señal
**Cuando** se abre «Bitácora»
**Entonces** dice que necesita conexión (`RequiereConexion`, fuera de D11).
