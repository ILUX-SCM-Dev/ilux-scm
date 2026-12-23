# #51 · Soporte de recepción en PDF y en Excel

Criterios de aceptación del #51: el PDF (PR #162) y el Excel (PR 2).
Fuentes: requerimientos §11.1, D7, D11, D20, D25, RN8, RN9 y la matriz de `diseno/03-permisos.md` («PDF de remisión y de recepción»).

## Se arma al recibir y no cambia

**Dado** una remisión despachada
**Cuando** un perfil Operativo la recibe y firma, con señal o desde la cola sin conexión
**Entonces** en la misma transacción se arma el soporte de recepción en PDF y se guarda en PostgreSQL (`Recepcion.pdf_oficial`) con su huella SHA-256 (`pdf_sha256`)
**Y** la huella queda en el registro «Recibió» de la bitácora (`soporte_sha256`).

**Dado** un soporte ya guardado
**Cuando** cambian el catálogo, la remisión (una versión nueva) o la configuración
**Entonces** el soporte descargado es byte a byte el que se guardó y su huella no cambia.

## Sale de la foto de la versión firmada (RN9, RN8)

**Dado** una remisión cuya versión 1 se firmó, aunque almacén haya sacado después la versión 2 o el catálogo haya cambiado
**Cuando** se arma el soporte
**Entonces** el material, la unidad y la cantidad enviada salen de la foto de la versión 1 (`VersionRemision.contenido`), no del catálogo de hoy ni de la versión vigente
**Y** cada fila dice lo recibido, el resultado («Recibido» o «Con novedad») y la novedad
**Y** el soporte lleva la imagen de la firma, quién recibió, cuándo firmó (hora del celular) y cuándo llegó al servidor, y la huella de la firma
**Y** no lleva precios ni existencias.

**Dado** que la versión que se muestra de la remisión no es la firmada
**Cuando** se ve la remisión en pantalla, su PDF o su Excel
**Entonces** el aviso de RN8 dice qué versión se firmó y que «Su soporte de recepción tiene la firma».

## Formato y hojas

**Dado** que el administrador llenó el código, la versión y la vigencia del formato del soporte en la configuración
**Cuando** se arma un soporte
**Entonces** el encabezado los muestra; si están vacíos, no se inventan
**Y** cada hoja dice «Soporte de recepción · Remisión N vX · Página P».

## Recepciones anteriores al #51

**Dado** una recepción firmada antes del #51, sin soporte guardado
**Cuando** alguien con permiso lo pide por primera vez
**Entonces** se arma desde la foto de la versión firmada, con la leyenda «Generado el [fecha], después de la firma», se guarda y queda en la bitácora («Generó»)
**Y** los pedidos siguientes devuelven ese mismo archivo (nunca se vuelve a armar ni se sobrescribe).

## Permisos y conexión

**Dado** un soporte de recepción
**Cuando** lo pide un perfil Almacén, Líder, Director o Administrador
**Entonces** lo descarga.
**Cuando** lo pide un Operativo que hizo la solicitud o que recibió la remisión
**Entonces** lo descarga.
**Cuando** lo pide cualquier otro Operativo
**Entonces** recibe 403 con «Solo ves el soporte de las remisiones de tus solicitudes o de las que recibiste.»

**Dado** que no hay señal
**Cuando** se ve la sección Recepción de la remisión o la pantalla del QR de quien recibió
**Entonces** los botones «Soporte de recepción» y «Excel del soporte» están desactivados y la pantalla dice «Necesitas conexión para descargarlo.» (D11: los documentos no se descargan sin conexión).

## Excel del soporte

**Dado** una recepción
**Cuando** alguien con permiso pide el Excel del soporte
**Entonces** se arma en ese momento y no se guarda (D25), con el mismo permiso que el PDF (403 para otro Operativo)
**Y** la hoja «Soporte» trae la remisión, la versión firmada, cliente, proyecto, solicitud, quién recibió, cuándo firmó y cuándo llegó, si hubo novedades, la huella de la firma y la huella del PDF del soporte
**Y** la hoja «Elementos» trae, desde la misma foto de la versión firmada que el PDF: código, material, unidad, enviado, recibido, resultado y novedad, con las cantidades como números y sin precios
**Y** cada hoja tiene su tabla de Excel desde la fila 1
**Y** no lleva la imagen de la firma: un Excel se puede editar; la firma que vale es la del PDF, y el Excel cita su huella.

**Dado** una recepción anterior al #51, sin PDF guardado
**Cuando** se pide su Excel
**Entonces** primero se arma y se guarda el PDF (una sola vez, con su leyenda y en la bitácora), para que el Excel cite su huella.

## Pendiente con ILUX

- El código, la versión y la vigencia del formato del soporte en su Sistema Integrado de Gestión. Mientras no lleguen, los campos quedan vacíos y el encabezado dice «Sistema de Control de Materiales (SCM)».
