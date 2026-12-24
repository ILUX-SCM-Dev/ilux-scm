# Despliegue en DigitalOcean

Cómo montar el SCM en App Platform (D24, ADR 0005), actualizarlo y volver atrás. **Todavía no se ha desplegado:** falta la cuenta de ILUX (P11) y el dominio (P12). Al final está qué se probó en local y qué se comprueba al montar el entorno.

Primero se hace todo esto en el **entorno de pruebas**, con datos inventados, y después en producción.

## Lo que debe estar antes

| Qué | Quién |
|---|---|
| Cuenta de DigitalOcean a nombre de ILUX, con su medio de pago, y el equipo como miembro | ILUX (P11) |
| Subdominio y quién cambia el DNS | ILUX (P12) |
| Repositorio privado (T1). App Platform necesita permiso para leerlo | Equipo |
| Dónde se guardan las claves y la copia externa semanal ([`respaldos.md`](respaldos.md)) | Equipo e ILUX |

**El dominio va antes de la primera remisión real.** Los códigos QR impresos llevan esa dirección: si cambia después, los papeles ya entregados apuntan a la vieja.

## Archivos

- [`.do/app.yaml`](../../.do/app.yaml): la especificación de la app. Lo que dice `PENDIENTE` se completa con los nombres reales. No lleva secretos.
- [`scripts/operacion/usuarios_base.sql`](../../scripts/operacion/usuarios_base.sql): permisos de los dos usuarios de la base.
- [`Dockerfile`](../../Dockerfile): la imagen, la misma que construye el CI.

## Primer despliegue

1. **PostgreSQL 17 y Valkey 8 gestionados**, en Nueva York (`nyc1`) y en la misma red privada. Sin acceso público: en las fuentes de confianza queda solo la app.
2. **Dos usuarios en la base.** Crea `scm_migra` y `scm_app` en el panel y sigue los pasos del encabezado de `usuarios_base.sql`. La app entra con `scm_app`, que no puede cambiar tablas ni tocar la bitácora o las firmas.
3. **La especificación.** Completa los nombres de los clústeres y la red privada en `.do/app.yaml`, valídala y crea la app:

   ```bash
   doctl apps spec validate .do/app.yaml
   doctl apps create --spec .do/app.yaml
   ```

4. **Las claves.** En el panel, pon `DJANGO_SECRET_KEY` en `web` y otra distinta en `migraciones`. Genera cada una así:

   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(50))"
   ```

   La de `web` se guarda también en el gestor de claves del equipo: con ella se firman los QR.
5. **Permisos.** Al terminar la primera migración, corre `usuarios_base.sql` con `scm_migra`. Hasta entonces la app no puede leer las tablas; es normal que el primer despliegue no pase el chequeo de salud. Vuelve a desplegar.
6. **El primer administrador.** En la consola de `web`: `python manage.py createsuperuser`. Entra con esa cuenta, crea en Gestión un usuario con perfil Administrador para cada persona que lo necesite y guarda la primera solo para emergencias. **No corras `cargar_demo` ni `datos_sinteticos`:** son para desarrollo.
7. **Configura la empresa** en Gestión: nombre, logo, prefijos, formatos y unidades. Después carga el catálogo, los clientes y los proyectos.
8. **El dominio.** Agrégalo en `domains` y crea el registro DNS que indique el panel. Cuando funcione el certificado, sube `SCM_HSTS_SEGUNDOS` de un día (`86400`) a un año (`31536000`).
9. **Monitoreo.** Un chequeo de DigitalOcean Uptime a `https://<dominio>/api/salud/`, con avisos al equipo y a Tecnología de ILUX. Esa ruta avisa también si se cae Valkey; la que usa la plataforma (`/api/salud/app/`) no, porque la app sigue funcionando sin él.

## Variables

| Variable | Para qué | ¿Obligatoria? |
|---|---|---|
| `DJANGO_SECRET_KEY` | Firma los QR. **No cambiarla:** los impresos dejarían de servir | Sí |
| `DATABASE_URL` | Conexión a PostgreSQL | Sí |
| `DATABASE_CA_CERT` | Certificado de la autoridad: comprueba que el servidor sea el correcto | En producción, sí (D26) |
| `VALKEY_URL` | Caché, bloqueo por intentos y avisos en vivo entre procesos | En producción, sí |
| `DJANGO_ALLOWED_HOSTS` | Dominios que atiende, separados por comas | Sí |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Los mismos, con `https://` | Sí |
| `SCM_URL_PUBLICA` | Dirección que queda en los QR | En producción, sí |
| `SCM_CABECERA_IP` | Cabecera donde la plataforma pone la IP del cliente: `do-connecting-ip`. Sin ella, todas las personas comparten el mismo límite de peticiones y la bitácora guarda la IP de la plataforma | En producción, sí |
| `SCM_BD_CONEXIONES` | Conexiones a PostgreSQL por proceso. La imagen arranca 2 procesos: 2 × 5 = 10. Al actualizar, la versión nueva y la vieja corren juntas un momento: 20 de las 22 que da el plan de 1 GiB. Subirla solo si se contrata uno más grande | No (5) |
| `SCM_HSTS_SEGUNDOS` | Cuánto recuerda el navegador que solo use HTTPS | No (un día) |

## Actualizar

1. El cambio ya está en `main` con el CI en verde y se probó en el entorno de pruebas.
2. Si trae migraciones, haz una copia antes ([`respaldos.md`](respaldos.md)).
3. En el panel, **Deploy**. La especificación no despliega sola al mezclar: lo aprueba una persona. Primero corre `migraciones` y luego cambia la app.
4. Comprueba:
   - `https://<dominio>/api/salud/` responde `"ok": true`.
   - Se puede entrar y el indicador dice «En línea · en vivo».
   - Se abre el PDF de una remisión existente.
5. Las personas con la app abierta reciben la versión nueva al volver a abrirla. Lo que tengan guardado sin señal se conserva.

## Volver atrás

- **Solo cambió el código:** en el panel, Rollback al despliegue anterior.
- **También hubo una migración:** el Rollback **no** deshace la base. Si la versión anterior funciona con las tablas nuevas, que es lo normal cuando solo se agregan columnas, basta el Rollback. Si no, restaura la copia de antes en una base nueva y apunta la app a ella. Se pierde lo guardado desde la copia, así que esa decisión es de ILUX.

## Qué está comprobado y qué falta

**Comprobado en local, el 23 de diciembre de 2026:**

- La imagen de producción arranca y sirve la app contra PostgreSQL 17 y Valkey 8.
- `.do/app.yaml` cumple el [esquema oficial de la API](https://github.com/digitalocean/openapi) de DigitalOcean.
- Las migraciones corren con `scm_migra`. Con `scm_app` funciona todo el flujo, de la solicitud a la recepción, y la base le niega borrar o cambiar la bitácora y las firmas, desactivar esa protección y crear o borrar tablas.
- Un respaldo restaurado queda funcionando después de correr otra vez `usuarios_base.sql`.

**Por comprobar en el entorno de pruebas:**

- [ ] Que la plataforma acepte el mismo clúster dos veces en `databases`, una por usuario. Si no, `DATABASE_URL` de `migraciones` va como secreto.
- [ ] Que `${bd.CA_CERT}` llegue completo y que el certificado incluya el nombre de la red privada. Si no lo incluye, la URL lleva `sslmode=verify-ca`.
- [ ] Que la conexión cifrada a Valkey (`rediss://`) funcione sin entregar un certificado aparte.
- [ ] Que un fallo en `migraciones` detenga el despliegue. La documentación solo dice que corre antes.
- [ ] Que `do-connecting-ip` llegue con la IP de la persona y que, si alguien la escribe a mano, la plataforma la reemplace. Se comprueba iniciando sesión con `curl -H "do-connecting-ip: 1.2.3.4"` y mirando la IP en la bitácora.
- [ ] Cómo programar `python manage.py limpiar_sincronizacion` una vez al día (AUD-79). El esquema de la API no trae tareas programadas; si el panel tampoco, se corre a mano cada mes. Mientras no corra solo se acumulan filas.
- [ ] El chequeo de salud y los avisos en vivo durante una jornada completa.
- [ ] Tiempos con la carga esperada y tamaño de la máquina ([#68](https://github.com/ILUX-SCM-Dev/ilux-scm/issues/68)).
