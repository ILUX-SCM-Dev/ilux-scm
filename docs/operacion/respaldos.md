# Respaldos y restauración

Cómo se cumple D25 (regla 3-2-1) y qué hacer cuando toca restaurar. Todo está en PostgreSQL: datos, firmas, PDF oficiales y logo. **No hay archivos sueltos que copiar.**

| Copia | Quién la hace | Cuánto se guarda | Estado |
|---|---|---|---|
| 1. La base en uso | DigitalOcean | Siempre | Falta contratar el entorno |
| 2. Diaria, con punto en el tiempo | DigitalOcean, automática | 7 días | Falta contratar el entorno |
| 3. Externa, cifrada, en otro proveedor | `scripts/operacion/respaldar.sh`, cada semana y antes de cada migración | 12 semanas | El guion está probado. Falta elegir dónde se guarda y quién lo corre |

## Lo que hay que guardar aparte de la base

Sin estas dos cosas el respaldo no alcanza. Van en el gestor de claves del equipo, **no** junto a la copia ni en este repositorio.

- **La clave de cifrado.** Sin ella la copia externa no se puede abrir, ni siquiera por nosotros.
- **`DJANGO_SECRET_KEY`.** Con ella se firman los códigos QR. Si la aplicación restaurada arranca con otra, **los QR ya impresos dejan de servir** y todas las personas tienen que volver a iniciar sesión.

## Hacer una copia

Necesita Docker, bash (en Windows, Git Bash) y openssl. La primera vez, crea la clave: `openssl rand -base64 32 > clave.txt`.

```bash
export DATABASE_URL='postgres://…'                    # la de la base que se copia
export CLAVE_RESPALDO_ARCHIVO=/ruta/segura/clave.txt
scripts/operacion/respaldar.sh /ruta/fuera/del/repositorio
```

Quedan dos archivos: la copia (`scm-AAAAMMDD-HHMMSS.dump.enc`) y su huella (`.sha256`). Se guardan juntos. El guion no acepta una carpeta dentro del repositorio, que es público, y no deja copias a medias.

Haz también el inventario, desde `backend/` y con la misma `DATABASE_URL`. No lleva datos, solo cuentas y huellas:

```bash
python manage.py inventario_integridad --salida /ruta/fuera/del/repositorio/antes.json
```

Hazlos seguidos y sin nadie trabajando: si alguien guarda algo entre los dos, la comparación marcará esa diferencia.

## Restaurar

Siempre en una base **nueva y vacía**. El guion no toca una base que ya tenga tablas, así que no se puede borrar la de producción por error.

1. Crea una base vacía.
2. Restaura. Si algo falla a mitad de camino, la base queda vacía como estaba.

   ```bash
   export DESTINO_URL='postgres://…'                  # la base nueva
   export CLAVE_RESPALDO_ARCHIVO=/ruta/segura/clave.txt
   scripts/operacion/restaurar.sh scm-AAAAMMDD-HHMMSS.dump.enc
   ```

3. Comprueba, desde `backend/` y con `DATABASE_URL` apuntando a la base nueva. Los tres deben terminar sin error:

   ```bash
   python manage.py migrate --check
   python manage.py inventario_integridad --comparar antes.json
   python manage.py diagnosticar_firmas
   ```

4. Abre la aplicación contra la base nueva, con **la misma `DJANGO_SECRET_KEY`**, y revisa una solicitud firmada, el PDF de una remisión recibida y un QR impreso.
5. Solo entonces cambia `DATABASE_URL` en producción. La base anterior no se borra hasta que ILUX confirme que todo está.

La copia se hace sin dueños ni permisos. Si la base usa dos usuarios (uno para migrar y otro para la aplicación), hay que volver a darle los permisos al segundo antes del paso 4.

Si las migraciones no están al día, la copia es de una versión anterior de la aplicación: despliega esa versión, comprueba y después actualiza.

## Simulacro

`scripts/operacion/simulacro.sh` hace todo lo anterior en el computador, con datos inventados y dos bases propias que borra al final. También comprueba que se niegue a restaurar sobre una base con datos, a usar una copia dañada y a guardar dentro del repositorio.

**Corrido el 23 de diciembre de 2026**, con PostgreSQL 17 en Docker:

| Qué | Resultado |
|---|---|
| Base de prueba | 36 tablas, 2.117 filas, 24 firmas, 17 PDF de remisión, 8 soportes, logo |
| Copia cifrada | 1,5 MB, hecha en 2 s |
| Restaurar y comprobar | 9 s; iguales tabla por tabla, con los disparadores que protegen la bitácora, y todas las huellas coinciden |
| Copia dañada, base con datos, carpeta del repositorio | Las tres rechazadas |
| Aplicación (imagen Docker) contra la base restaurada, sin carpeta de archivos | Entra; se ven las firmas, el logo y el historial; salen los PDF de la solicitud, la remisión y el soporte |

Estos tiempos **no** demuestran la meta de volver a operar en menos de 4 horas: la base es pequeña y está en el mismo computador. Eso se mide en el entorno de pruebas de DigitalOcean.

## Prueba trimestral (D25)

La primera, antes de salir a producción. Se restaura una copia externa de verdad en una base de prueba y se llena esta acta:

| Fecha | Copia usada | Quién | Minutos hasta comprobar | ¿Igual al inventario? | Qué se corrigió |
|---|---|---|---|---|---|
| | | | | | |

## Falta decidir

- El proveedor y la carpeta de la copia externa, y quién la corre cada semana.
- Quién guarda la clave de cifrado y quién más puede leerla.
- El tamaño real de los documentos, con uso de verdad (D25).
