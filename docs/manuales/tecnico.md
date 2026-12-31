# Manual técnico

Para quien instala, actualiza y mantiene el SCM. Supone que sabes usar una terminal, Docker y Git. El detalle de cada tarea está en [`docs/operacion/`](../operacion/); aquí está el mapa y lo que hay que hacer en cada caso.

## Cómo está hecho

```text
Celular o navegador ──HTTPS y WebSocket──▶ App (una imagen Docker) ──▶ PostgreSQL 17: datos, firmas, PDF y logo
  · app instalable (React)                   · Django + Uvicorn      ──▶ Valkey 8: caché, bloqueos y avisos en vivo
  · copia local para trabajar sin señal      · sirve la API y la pantalla
```

- **Una instalación por empresa.** Nombre, logo, colores, formatos y numeración salen de la configuración, no del código.
- **Todo lo importante está en PostgreSQL.** No hay archivos sueltos que respaldar. Valkey se puede borrar sin perder datos.
- **Las reglas viven en la capa de servicios** (`servicios.py` de cada módulo). La pantalla solo muestra y pide.

Más en [`docs/diseno/`](../diseno/README.md) y las decisiones de arquitectura en [`docs/adr/`](../adr/README.md).

## Instalar

| Dónde | Guía |
|---|---|
| En tu computador, para probar o desarrollar | [`README.md`](../../README.md) |
| En DigitalOcean | [`despliegue.md`](../operacion/despliegue.md), con la lista de variables |

Después, la [carga inicial](../operacion/carga-inicial.md): empresa, logo, unidades, catálogo, proyectos, usuarios y número de remisión.

## Tareas

| Tarea | Cómo |
|---|---|
| Actualizar a una versión nueva | [`despliegue.md`](../operacion/despliegue.md#actualizar). Si trae migraciones, copia antes |
| Volver a la versión anterior | [`despliegue.md`](../operacion/despliegue.md#volver-atrás) |
| Hacer y guardar la copia semanal | [`respaldos.md`](../operacion/respaldos.md#hacer-una-copia) |
| Restaurar | [`respaldos.md`](../operacion/respaldos.md#restaurar). Siempre en una base nueva |
| Comprobar que las firmas están completas | [`integridad.md`](../operacion/integridad.md) |
| Revisar un catálogo sin guardarlo | `python manage.py importar_catalogo archivo.xlsx --vista-previa` |
| Limpiar lo viejo de la sincronización y los avisos leídos | `python manage.py limpiar_sincronizacion`, una vez al día. `.do/app.yaml` **todavía no la programa** (AUD-79). Si no corre, nada falla: solo se acumulan filas |

**Nunca en producción:** `cargar_demo`, `datos_sinteticos`, `documentos_ejemplo` ni las pruebas de carga.

## Quitar un acceso

| Caso | Qué hacer |
|---|---|
| Una persona se retira o pierde el celular | En Gestión › Usuarios, **Desactivar**. Su sesión y sus avisos en vivo se cierran en el acto |
| El único administrador perdió su clave | En la consola del servidor: `python manage.py changepassword <usuario>` |
| Alguien del equipo técnico se va | Quitarlo de DigitalOcean, GitHub, el dominio y el gestor de claves, y rotar lo que haya conocido |

Lo guardado en un celular perdido se borra al cerrar sesión, pero no a distancia. Contiene el catálogo, los proyectos, las solicitudes de esa persona y las remisiones en camino. No contiene firmas ajenas.

## Rotar claves

| Clave | Cómo | Qué pasa |
|---|---|---|
| **`DJANGO_SECRET_KEY`** | **No se rota de rutina.** Con ella se firman los QR | Los QR impresos dejan de abrir |
| Contraseña de la base (`scm_app`, `scm_migra`) | En el panel, y volver a desplegar | Un corte de segundos |
| Valkey | En el panel, y volver a desplegar | Se reinicia la caché. No se pierden datos |
| Clave de los respaldos | Crear una nueva y usarla desde la próxima copia | **Conservar la anterior** mientras existan copias hechas con ella |

**Si se filtró `DJANGO_SECRET_KEY`,** hay que cambiarla aunque duela: con ella se pueden fabricar códigos QR que parecen válidos. Para recibirlos igual se necesita una cuenta. Después de cambiarla, descarga otra vez el PDF de las remisiones que van en camino y reemplaza los impresos.

## Qué vigilar

- **`/api/salud/`** responde `"ok": true` cuando la app, la base y Valkey están bien. Va en el monitoreo externo.
- **Conexiones de la base.** La app usa como máximo `SCM_BD_CONEXIONES` por proceso.
- **Espacio de la base.** Cada remisión recibida ocupa entre 100 y 150 KB, con sus PDF y su firma.
- **Dependencias.** Dependabot avisa en GitHub. El CI no deja mezclar con una vulnerabilidad conocida.

## Solución de problemas

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| La app no arranca y el registro dice que falta una variable | Es a propósito: en producción nada sensible tiene valor por defecto | Completar las [variables](../operacion/despliegue.md#variables) |
| `400 Bad Request` en todas las páginas | El dominio no está en `DJANGO_ALLOWED_HOSTS` | Agregarlo y desplegar |
| Entrar da error de CSRF | Falta el dominio con `https://` en `DJANGO_CSRF_TRUSTED_ORIGINS` | Agregarlo y desplegar |
| Dice «En línea», pero no «en vivo» | El WebSocket no pasa, o Valkey está caído | Mirar `/api/salud/`. La app sigue funcionando; hay que recargar para ver lo de otros |
| Todos reciben «Demasiados inicios de sesión» a la vez | La app ve una sola IP para todo el mundo | Revisar `SCM_CABECERA_IP` |
| Un usuario no puede entrar y la clave está bien | Bloqueado por 5 intentos | Esperar 15 minutos o restablecerle la clave, que quita el bloqueo. En la bitácora queda el intento, con su IP |
| Un PDF sale sin logo | El logo no se ha subido, o es de antes del cambio | Los PDF ya emitidos no cambian: es lo esperado |
| Un QR bueno dice que no es de una remisión | Se cambió `DJANGO_SECRET_KEY`, o es de otro entorno | Descargar el PDF otra vez |
| Una persona tiene cosas que «no se envían» | Está sin señal, o el servidor las rechazó | En su celular, **Pendientes** dice el motivo |

Los errores del servidor salen en el registro de la plataforma con su traza completa. Al reportar uno, incluye la hora, el usuario y lo que estaba haciendo; **nunca** claves ni capturas con datos de personas.

## Dónde está cada cosa en el código

| Carpeta | Qué tiene |
|---|---|
| `backend/cuentas` | Usuarios, sesión, perfiles y permisos |
| `backend/solicitudes`, `remisiones`, `recepcion` | El flujo principal y sus documentos |
| `backend/catalogo`, `proyectos`, `configuracion` | Los datos maestros |
| `backend/auditoria`, `notificaciones`, `sincronizacion`, `reportes` | Bitácora, avisos en vivo, trabajo sin señal y Excel |
| `frontend/src` | La app. `sinconexion/` es la cola del celular y `vivo/`, los avisos |

Para cambiar algo, sigue [`docs/flujo-de-trabajo.md`](../flujo-de-trabajo.md).
