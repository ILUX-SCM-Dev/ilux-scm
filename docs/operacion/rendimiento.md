# Rendimiento de los Excel

Cuánto tarda y cuánta memoria usa el Excel consolidado, medido el 23 de diciembre de 2026 (AUD-56 en #188 y AUD-57 en #189).

**En resumen:** un año de uso normal se descarga en segundos. El libro tiene un tope para que nadie pueda dejar sin memoria al servidor, y la pantalla avisa cuando se alcanza.

## Consolidado

| Remisiones × elementos | Antes | Ahora | Consultas ahora | Memoria pico ahora | Tamaño |
|---|---|---|---|---|---|
| 100 × 20 | — | 0,8 s | 16 | 20 MB | 0,13 MB |
| 100 × 50 | 28 s, 5.313 consultas, 66 MB | 1,6 s | 16 | — | 0,29 MB |
| 500 × 50 | **380 s** | 8,1 s | 16 | 231 MB | 1,41 MB |
| 1.000 × 50 (llega al tope) | — | 8,9 s | 16 | 283 MB | 1,47 MB |
| 5.000 × 10 (llega al tope) | — | 14,8 s | 16 | 390 MB | 1,91 MB |

La raya es una combinación que no se midió. Sin el tope, 1.000 × 50 tardaba 22 s y usaba 462 MB.

Las tres causas y su arreglo:

1. **Consultas por cada elemento.** El número de la remisión leía la configuración de la empresa cada vez. Ahora se lee una vez.
2. **Buscar la última fila de la hoja** después de agregar cada una. openpyxl recorre toda la hoja para responder, así que el tiempo crecía al cuadrado. Afectaba a todos los Excel.
3. **Armar el estilo de cada celda.** Ahora se arma uno por columna y se copia.

## Topes

- 5.000 solicitudes y 5.000 remisiones por libro (#53).
- 25.000 filas en cada hoja de elementos. Se detiene entre documentos: ninguna remisión sale a medias.

Al llegar a un tope, la hoja «Filtros» dice qué falta y la pantalla pide acortar el periodo, sin borrar los filtros. Los topes están en `reportes/consolidado.py` (`TOPE` y `TOPE_ELEMENTOS`). Antes de subirlos hay que medir otra vez: 25.000 filas ya usan unos 230 MB **por cada persona** que descarga a la vez.

## Exportación completa

Con 500 remisiones de 50 elementos tarda 5,1 s y usa 120 MB. **No tiene tope**, porque su propósito es sacar todos los datos, y solo la descarga el administrador. Crece con los años de uso y con la bitácora: conviene volver a medirla cuando pase de unas 100.000 filas.

## Cómo repetir la medición

```bash
cd backend
python manage.py medir_consolidado 100x20 500x50 1000x50            # tiempo
python manage.py medir_consolidado 500x50 --memoria                 # memoria pico (el tiempo sale inflado)
python manage.py medir_consolidado 100x50 --sin-foto                # como las remisiones más antiguas
```

El comando crea los datos dentro de una transacción y la deshace: no deja nada en la base. Solo corre en desarrollo y no va en el CI.

## Límites de esta medición

Se hizo en un computador de desarrollo (Windows, 16 núcleos, PostgreSQL en Docker), con una sola descarga a la vez y datos sintéticos con PDF de 50 KB. El servidor de producción será más lento. **Falta repetirla en el entorno de pruebas de DigitalOcean**, cuando exista, para confirmar que cabe en el contenedor elegido.
