# Lista de verificación de seguridad

Cada punto de D26, con lo que lo demuestra. Revisada el 24 de diciembre de 2026. **No cierra el [#2](https://github.com/ILUX-SCM-Dev/ilux-scm/issues/2):** hay puntos que solo se comprueban en producción o que decide ILUX.

- **Verificado:** hay una prueba automática que falla si se pierde, o se probó con la imagen de producción en local.
- **En producción:** está preparado, pero se comprueba al desplegar ([`despliegue.md`](despliegue.md)).
- **De ILUX:** no lo resuelve el equipo.

El doble factor y el cierre por inactividad **no van**: ILUX los quitó el 14 de diciembre (D26). El #2 todavía menciona el primero.

## Sesión e ingreso

| Punto | Estado | Con qué |
|---|---|---|
| Cookie HttpOnly, Secure y SameSite | Verificado | `config/tests_produccion.py`, `cuentas/tests.py` |
| CSRF en toda acción | Verificado | `cuentas/tests.py` |
| Contraseñas con Argon2 | Verificado | `cuentas/tests.py` |
| Contraseña de 10 caracteres o más, no solo números, no de las más comunes y no igual al nombre o al usuario (D33) | Verificado, con un riesgo aceptado | `cuentas/tests_clave.py`. Ver «Riesgos que quedan» |
| Bloqueo a los 5 fallos, por 15 minutos | Verificado | `cuentas/tests.py`. Una ráfaga simultánea pasaba el límite: AUD-68, corregido en el #232 |
| Límite de peticiones por IP y por usuario | Verificado; en producción, la cabecera | `config/tests_red.py`. Se evitaba inventando una cabecera: AUD-61, corregido en el #236. Abajo, qué pasa cuando muchos entran a la vez |
| La sesión vence a las horas configuradas | Verificado | `cuentas/tests.py` |
| Desactivar a alguien cierra sus sesiones | Verificado | `cuentas/tests.py`, `notificaciones/tests.py` |

## Permisos y datos

| Punto | Estado | Con qué |
|---|---|---|
| Sin sesión, ninguna ruta de la API responde | Verificado | `config/tests_produccion.py` recorre **todas**. Solo quedan abiertas la salud, el ingreso, y el nombre, el color y el logo de la empresa |
| Permisos por perfil | Verificado | `cuentas/tests_matriz.py` prueba cada perfil contra cada acción por la API; además `cuentas/tests_permisos.py` y las pruebas de cada módulo |
| El QR no dice nada sin sesión y no se puede inventar | Verificado | `remisiones/tests_documentos.py` |
| La bitácora y las firmas no se cambian ni se borran | Verificado | `auditoria/tests.py` y `tests_firmas.py`: lo impide la base, no solo la app |
| Los avisos en vivo exigen sesión y el mismo dominio | Verificado | `notificaciones/tests.py` |
| La app usa un usuario de la base sin privilegios | En producción | Probado en local con `usuarios_base.sql` ([`despliegue.md`](despliegue.md)) |
| Base sin acceso público y cifrada en reposo | En producción | Lo da el servicio gestionado; se revisa en el panel |
| Conexión a la base con certificado verificado | En producción | `config/tests_tls.py`. Probado contra un PostgreSQL con TLS |

## Aplicación y dependencias

| Punto | Estado | Con qué |
|---|---|---|
| HTTPS siempre, con HSTS | Verificado en la configuración; en producción, el dominio | `config/tests_produccion.py` |
| Política de contenido (CSP), sin marcos ajenos y sin caché en la API | Verificado | `remisiones/tests_seguridad.py` |
| `check --deploy` sin advertencias | Verificado | Lo corre el CI |
| Un dato mal formado responde 400, no 500 | Verificado | AUD-69: `config/tests_entrada.py` y `cuentas/tests.py` |
| Dependencias sin vulnerabilidades conocidas | Verificado, con una excepción | El CI corre pip-audit y npm audit. La excepción es la CVE-2026-137940 de Pillow, sin versión corregida; la función afectada no se usa |
| Ninguna clave real en el repositorio | Verificado | gitleaks sobre los 130 commits: 5 avisos, todos claves inventadas de `cuentas/tests_usuarios.py` |
| Todo cambio entra por PR con el CI en verde | Verificado | `main` protegida, también para administradores |
| OWASP ZAP sin hallazgos altos | Verificado en local | Ver abajo |

## Operación

| Punto | Estado | Con qué |
|---|---|---|
| Restauración de un respaldo probada | Verificado en local; falta la primera de verdad | [`respaldos.md`](respaldos.md) |
| Claves nuevas para producción | En producción | [`despliegue.md`](despliegue.md), paso 4 |
| Avisos de caída y de errores al equipo y a Tecnología de ILUX | En producción | Uptime y Sentry (D24). Sentry no está instalado: necesita la cuenta |
| Repositorio privado antes de producción (T1) | De ILUX y el equipo | |
| Política de tratamiento de datos (Ley 1581) y si hace falta la cédula | De ILUX | |

## OWASP ZAP

Solo contra la imagen de producción en el computador, con datos inventados. **Nunca contra un servidor de verdad.**

| Escaneo | Resultado |
|---|---|
| Base (sin sesión, pasivo) | 0 fallas, 5 avisos menores, 63 comprobaciones pasan |
| Activo sobre la API, con sesión de administrador (64 rutas) | 19.595 peticiones: ningún error 500, 117 comprobaciones pasan, 4 avisos. Ninguno es un hallazgo real (abajo) |

**Lo que encontró y se corrigió:** respuestas 500 ante datos mal formados (AUD-69). Una sonda propia de 28.210 peticiones pasó de 64 errores 500 a ninguno.

**Avisos que se dejan así:**

- «SQL Injection» al crear clientes y elementos del catálogo: **falso positivo, comprobado.** La herramienta manda dos veces casi el mismo texto y compara: la primera crea el registro (201) y la segunda responde 400 porque el nombre ya existe. El texto quedó guardado tal cual, y Django manda los valores aparte de la consulta.
- `style-src 'unsafe-inline'`: React y el lector de QR ponen estilos en línea. Los programas sí están restringidos a los propios.
- La cookie `csrftoken` no es HttpOnly: la app necesita leerla para mandarla en cada petición. La de la sesión sí lo es.
- Faltan `Cross-Origin-Embedder-Policy` y `Cross-Origin-Resource-Policy`: solo hacen falta para aislar funciones que la app no usa.
- El PDF, el Excel y las imágenes no son JSON, y la portada se puede guardar en caché: es lo esperado.

Para repetir el escaneo base, con la app local en el puerto 8080:

```bash
docker run --rm -t ghcr.io/zaproxy/zaproxy:stable zap-baseline.py -t http://host.docker.internal:8080
```

## Muchas personas entrando desde la misma red

Una oficina sale a internet con una sola IP, y el límite sin sesión es por IP: **30 inicios de sesión y 120 peticiones por minuto**. El nombre y el logo de la empresa y el token CSRF, que la app pide cada vez que se abre, tienen un límite aparte de **600 por minuto** (AUD-91): antes gastaban las 120, y una oficina con mucha gente se quedaba sin logo y sin poder entrar. Así, lo que manda es el inicio de sesión: **30 personas por minuto** desde la misma red. A la siguiente le sale «Demasiados inicios de sesión desde esta red. Espera un momento.» y entra al minuto. Ya adentro el límite es por usuario (600 por minuto) y la sesión dura las horas configuradas, 12 si no se cambia.

**Recomendación: dejarlo así.** En el día a día no se llega. El único momento parecido es la capacitación: que entren por grupos. Subirlo le daría más intentos por minuto a quien esté probando claves.

## Riesgos que quedan

- **La cabecera de la IP** (AUD-61): la documentación del proveedor dice que la agrega, pero no que reemplace una que mande el cliente. Se comprueba en el entorno de pruebas.
- **Con Valkey caído** no hay límite de peticiones ni bloqueo por intentos, para que la app siga funcionando (`config/cache_tolerante.py`). `/api/salud/` avisa.
- **Bloquear a otro:** quien sepa un nombre de usuario puede bloquearlo 15 minutos fallando a propósito. Es el costo de bloquear por usuario; queda en la bitácora.
- **Contraseñas con el nombre** (D33): se permite «ana.prueba2027», que es más fácil de adivinar que una clave al azar, y con esa cuenta se firma. El equipo lo aceptó para que la gente pueda crear y recordar la suya. Lo que ayuda: el bloqueo a los 5 intentos, el límite por minuto, la lista de claves comunes y que cada intento fallido queda en la bitácora. Conviene decirlo en la capacitación: agregar algo que no se adivine, no solo el año.
- **Dos alertas de Dependabot** (minimatch, gravedad media) en herramientas de desarrollo. No llegan al navegador ni al servidor.
- **La búsqueda de claves de GitHub está apagada** en el repositorio. Mientras sea público es gratis: conviene encenderla en Settings → Code security, junto con el bloqueo al subir.
