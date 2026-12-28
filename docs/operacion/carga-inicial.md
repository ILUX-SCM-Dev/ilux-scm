# Carga inicial

Cómo dejar lista una instalación nueva con los datos de la empresa: qué pedir, cómo revisarlo, en qué orden cargarlo y cómo comprobar que quedó bien. Se hace primero en el **entorno de pruebas** y después igual en producción.

La app ya debe estar desplegada, con el primer administrador creado ([`despliegue.md`](despliegue.md), pasos 1 a 6). **Los archivos con datos reales nunca se guardan en este repositorio:** es público.

## 1. Qué pedir

| Qué | Con qué detalle | Quién lo tiene |
|---|---|---|
| Datos de la empresa | Nombre, NIT, dirección, teléfono y correo | Administración |
| Logo | PNG o JPEG de hasta 512 KB, ojalá con fondo transparente | Comunicaciones |
| Datos de los formatos | Código, versión y vigencia de la remisión, la solicitud y el soporte de recepción | Sistema de gestión (SIG) |
| Unidades de medida | Código corto, nombre y si admite decimales (metros sí, unidades no) | Compras y Almacén |
| Catálogo | El archivo del punto 2 | Compras y Almacén |
| Clientes y proyectos activos | Nombre y NIT del cliente. Nombre y número del proyecto, y de qué cliente es | Líder de servicios |
| Personas | Nombre, apellidos, usuario y perfil: Operativo, Almacén, Líder, Director o Administrador | Líder de servicios |
| **Número de remisión** | El último usado en papel, **el mismo día del arranque** | Almacén |

La cédula es opcional. No la pidas hasta que la empresa defina su política de tratamiento de datos.

## 2. El archivo del catálogo

Excel (`.xlsx` o `.xls`) o CSV, con los datos en la primera hoja y los encabezados en la primera fila. Hay un ejemplo inventado en [`ejemplos/catalogo.csv`](ejemplos/catalogo.csv).

| Columna | Obligatoria | Reglas |
|---|---|---|
| `codigo` | Sí | Hasta 20 letras o números. No se repite |
| `nombre` | Sí | Hasta 255 letras |
| `grupo` | Sí | Hasta 80 letras. Si no existe, se crea: un grupo mal escrito queda como otro grupo |
| `unidad` | Sí | El código de una unidad que ya exista en la app |
| `tipo` | No | `MATERIAL`, `HERRAMIENTA` o `EQUIPO`. Conviene traerlo: sin él, la app lo supone por el grupo |

También sirve el archivo del sistema contable, con `k_sc_codigo_articulo`, `sc_detalle_articulo`, `sc_detalle_grupo` y `sc_tipo_unidad`. Las demás columnas se ignoran.

**Cuidado con los ceros a la izquierda.** Si Excel convierte `00126` en `126`, el código queda mal y nadie lo nota. La columna del código debe tener formato **Texto** antes de pegar los datos.

## 3. Cargar, en este orden

Todo se hace en la app, con una cuenta de Administrador, en **Gestión**. Así cada cambio queda en la bitácora.

1. **Empresa.** Escribe la identidad, los tres formatos, el prefijo de las solicitudes y los dígitos del número de remisión. Toca **Guardar configuración** y después **Subir logo**.
2. **Unidades.** Ya vienen `CANECA`, `KG`, `MT`, `TR` y `UNIDAD`. Agrega las que falten **antes** del catálogo.
3. **Catálogo.** Elige el archivo y toca **Revisar archivo**. No cambia nada todavía: dice cuántos entran, cuántos cambian y qué filas están mal. Si hay errores, corrige el archivo y vuelve a revisarlo. Cuando esté limpio, aplícalo.
4. **Proyectos y clientes.** Primero los clientes, que están abajo, y después los proyectos.
5. **Usuarios.** Uno por persona. La app muestra una clave temporal **una sola vez**: entrégasela solo a esa persona. Al entrar, la app le pide crear la suya.
6. **Número de remisión.** En Empresa, sección Números: si la última de papel fue la 5120, escribe **5121** y toca **Fijar**. Hazlo de último, el día del arranque. **Solo avanza:** si pones uno mayor por error, no se puede devolver.

### Poner la empresa por comando

Hace lo mismo que el paso 1, con las mismas reglas, y queda en la bitácora a nombre del administrador de `--usuario`. Sirve cuando la base se recrea seguido, como en el entorno de pruebas:

```bash
python manage.py configurar_empresa empresa.json --logo logo.png --usuario admin
python manage.py configurar_empresa --telefono "604 000 0000" --usuario admin    # un solo dato
```

El archivo tiene la forma de [`ejemplos/empresa.json`](ejemplos/empresa.json), que es inventado. Si algo está mal, el comando dice qué es y no cambia nada. Con `--help` salen todas las opciones.

### El nombre y el ícono de la app instalada

Dentro de la app salen el nombre y el logo de la empresa. Al **instalarla** en el celular o el computador, el nombre es «SCM» y el ícono es genérico, porque los dos quedan fijos al compilar. Si la empresa quiere los suyos, se cambian antes de construir la imagen, **en la copia privada de la instalación y nunca en este repositorio**:

1. En `frontend/vite.config.js`, `name` y `short_name` (hasta 12 letras).
2. En `frontend/public/`, los cuatro íconos, con los mismos nombres y tamaños: `icon-192.png`, `icon-512.png`, `icon-maskable-512.png` (con margen, porque Android lo recorta) y `apple-touch-icon.png`.

Quien ya la tenía instalada puede seguir viendo el ícono anterior hasta que la instale otra vez.

### Revisar el catálogo antes, sin la app en línea

El equipo puede revisar el archivo en su computador. Dice lo mismo que la pantalla, con todos los grupos nuevos, y no guarda nada:

```bash
cd backend
python manage.py importar_catalogo ruta/al/archivo.xlsx --vista-previa
```

Compara contra la base de ese computador: las unidades nuevas tienen que existir ahí también. Al terminar, borra el archivo.

## 4. Comprobar

- [ ] La pantalla de inicio de sesión muestra el nombre, el color y el logo de la empresa.
- [ ] En Catálogo, la cantidad de elementos coincide con la vista previa. Busca cinco al azar, y alguno que empiece por cero.
- [ ] Una unidad con decimales y otra sin decimales quedaron bien.
- [ ] Cada proyecto activo muestra su cliente.
- [ ] Una persona de cada perfil entra, crea su clave y ve solo lo suyo.
- [ ] En Empresa, «Próxima remisión» muestra el número que sigue al de papel, con los dígitos correctos.
- [ ] En la bitácora quedaron la configuración, la importación, los usuarios y el número.

**En el entorno de pruebas**, haz además el flujo completo: solicitud, firma, remisión, despacho y recepción con el QR. Mira que el PDF lleve el logo, el formato y el número correctos. **En producción no hagas pruebas:** cada solicitud y cada remisión gastan un número que no se vuelve a usar.

## 5. Si algo quedó mal

| Qué pasó | Qué hacer |
|---|---|
| Un nombre, grupo o unidad del catálogo | Corrige el archivo y vuelve a importarlo: actualiza por código |
| Un código mal escrito | Desde la pantalla el código no se cambia. Desactiva ese elemento y crea el correcto |
| Un elemento que sobra | Desactívalo. No se borra: puede estar en documentos |
| Un proyecto o cliente repetido | Elimínalo si no se ha usado, o archívalo |
| Un usuario mal creado | Edítalo, o elimínalo si nunca se ha usado |
| El número de remisión quedó más alto | No se devuelve. Habla con almacén: se sigue desde ahí |
