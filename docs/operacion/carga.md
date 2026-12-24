# Prueba de carga

¿Aguanta el SCM a 50 personas a la vez? (D18). Medido el 24 de diciembre de 2026 en un computador, con la imagen de producción limitada a **1 CPU y 1 GiB**, el tamaño contratado (D24). Datos inventados.

**En resumen:** sí para el uso de ILUX. Con 50 personas conectadas no falló ninguna petición y los datos quedaron bien. Lo que hace cada persona a ritmo normal responde en 0,4 s o menos el 95 % de las veces. **La meta de 500 ms para todas las respuestas no se cumple**: a ritmo normal el 95 % llega en 1,1 s, y con todos trabajando sin parar, en 3,7 s.

**Esto no reemplaza la prueba en DigitalOcean** ([#68](https://github.com/ILUX-SCM-Dev/ilux-scm/issues/68)). Allá cambian el procesador, la red y el cifrado de las conexiones.

## Resultado

| Meta (#68) | Ritmo normal, 50 personas | Jornada exigente, 30 personas | Jornada exigente, 50 personas |
|---|---|---|---|
| Solicitudes creadas en la prueba | 12 | 275 | 427 |
| Crear, enviar, firmar, despachar y recibir: el 95 % en menos de 500 ms | Sí: 0,4 s | No: 2,3 s. La mitad, en unos 0,1 s | No: 3,9 s. La mitad, en unos 0,3 s |
| Todas las respuestas: el 95 % en menos de 500 ms | No: 1,1 s. La mitad, en unos 0,3 s | No: 1,6 s. La mitad, en unos 0,2 s | No: 3,7 s. La mitad, en unos 0,4 s |
| Un PDF en menos de 3 s | Sí: el más lento, 1,1 s (8 PDF) | Sí: el 95 % en 0,9 s | Casi: el 95 % en 3 s. La mitad, en 0,2 s |
| Cero errores | Sí: 0 de 2.020 | Sí: 0 de 7.889 | Sí: 0 de 16.572 |
| CPU por debajo del 70 % | Sí: 10 % en promedio, con picos cortos al 100 % | Sí: 28 % en promedio, con picos al 100 % | Sí en promedio, 59 %. Llega al 100 % en los envíos de golpe |
| Memoria por debajo del 80 % | Sí: 63 % | Sí: 63 % | Sí: 60 % |

**Para comparar con la realidad:** en ILUX se crean unas 100 solicitudes al mes, o menos. Se diseña para 200 (P8), que son unas 9 por día hábil.

- **Ritmo normal:** todos con la app abierta, mirando y trabajando con calma. En 8 minutos se crearon 12 solicitudes, más del doble de lo que ILUX crea en un día. Lo que hace cada persona responde rápido. Lo que tarda es la actualización automática: cuando alguien envía o recibe, las 50 pantallas se ponen al día a la vez.
- **Jornada exigente:** todos trabajando sin parar y, dos veces, todos los celulares mandando de golpe lo que guardaron sin señal. En 15 minutos, 50 personas crearon 427 solicitudes: unos cuatro meses de ILUX. En los envíos de golpe se forma fila y las respuestas tardan de 3 a 5 segundos, pero ninguna falla ni se repite.

Tiempo de cada acción, en segundos: la mitad / el 95 %.

| Acción | Ritmo normal, 50 | Exigente, 30 | Exigente, 50 |
|---|---|---|---|
| Crear una solicitud | 0,04 / 0,1 | 0,1 / 1,4 | 0,1 / 3,8 |
| Enviarla | 0,1 / 0,1 | 0,1 / 1,4 | 0,1 / 3,6 |
| Aprobar y firmar | 0,1 / 0,2 | 0,1 / 1,5 | 0,4 / 3,4 |
| Preparar el despacho | 0,2 / 0,3 | 0,2 / 2,2 | 0,4 / 4,5 |
| Generar la remisión y su PDF | 0,2 / 0,3 | 0,2 / 3,8 | 0,5 / 4,9 |
| Despachar | 0,1 / 0,3 | 0,1 / 1,6 | 0,2 / 3,3 |
| Recibir y firmar | 0,4 / 0,8 | 0,3 / 4,4 | 0,5 / 3,1 |
| Abrir un PDF | 0,2 / 1,1 | 0,2 / 0,9 | 0,2 / 3,0 |
| Sacar el Excel consolidado | 1,4 / 1,4 | 2,1 / 6,9 | 5,2 / 11,6 |

A ritmo normal hay pocas repeticiones de cada acción, de 2 a 12. Ese 95 % es, en la práctica, la más lenta.

**Los datos quedaron bien.** Al final de cada corrida se revisan 11 cosas en la base: ningún número repetido ni saltado, una sola recepción por remisión, cada una con su firma y su soporte, y cada acción en la bitácora. En todas las corridas, todo cuadra.

## Antes y después de los arreglos

La misma jornada exigente, con 50 personas y 15 minutos, sobre la versión de la noche del 23 de diciembre (`d7a3602`) y sobre la del 24 con los arreglos de abajo.

| | Antes | Después |
|---|---|---|
| Peticiones que fallan | 6.801 de 18.532 (37 %) | **0 de 16.572** |
| La mitad de las respuestas | 1,1 s | **0,4 s** |
| El 95 % de las respuestas | 23,6 s | **3,7 s** |
| El 95 % al crear, enviar, firmar, despachar y recibir | 12,3 s | **3,9 s** |
| La mitad de los PDF | 0,8 s | **0,2 s** |
| El 95 % de los PDF | 3 s | 3 s |
| CPU en promedio | 83 % | **59 %** |
| Memoria | 81 % | **60 %** |

- Casi todas las fallas de antes son la misma: PostgreSQL no tenía más conexiones («too many clients»).
- 431 de esas fallas son consecuencia de otras: a 2 personas les falló el cambio de la clave temporal y el resto de la prueba quedaron sin poder entrar.
- Aun fallando, los datos quedaron bien también antes: las 11 revisiones cuadran.
- Es una corrida de cada una. Entre dos corridas iguales los tiempos cambian algo; la diferencia de errores es demasiado grande para ser casualidad.

## Qué hace cada persona de la prueba

Cada una entra con su usuario, deja abierta la conexión de avisos en vivo y trabaja como en la app:

| Perfil | De 50 | Qué hace |
|---|---|---|
| Operativo | 30 | Crea y envía solicitudes, mira las suyas, recibe y firma |
| Líder | 8 | Abre el panel, revisa, firma y descarga el PDF |
| Almacén | 7 | Prepara, genera, descarga el PDF y despacha |
| Consulta | 5 | Busca en el catálogo, el historial y la bitácora, y saca reportes |

- Entre una acción y otra pasan **de 30 a 90 segundos** en la jornada exigente, y **de 5 a 10 minutos** en el ritmo normal.
- En la jornada exigente, dos veces por corrida, **todos los operativos mandan de golpe** lo que tenían guardado sin señal. Una de cada cinco solicitudes se manda dos veces, como cuando se corta la señal: no se puede duplicar.
- El catálogo tiene 3.000 elementos.

## Hasta dónde llega

Con 50 personas **sin descanso**, una acción cada 4 a 12 segundos durante 3 minutos, el procesador llega a su tope: 95 % en promedio. No falla ninguna de las 2.890 peticiones, pero la mitad tarda 3,2 s y el 95 %, 7,8 s. **El límite es el procesador**, no la memoria (69 %) ni la base de datos.

## Cuellos que se encontraron

| Qué pasaba | Qué se hizo |
|---|---|
| Cada petición abría su propia conexión a PostgreSQL. Con 50 personas se agotaban las 22 del plan de 1 GiB: fallaron 3.180 de 8.434 peticiones | Un pool en la app, 10 conexiones como máximo (AUD-71, #253). Al actualizar, la versión vieja y la nueva corren juntas un momento: 20, y caben |
| Con cada cambio de una remisión, todos los celulares volvían a bajar el paquete para trabajar sin señal | Los avisos seguidos se juntan en una sola descarga, y el paquete pasó de 27 consultas a 10 (AUD-73, #254) |
| El historial leía la configuración de la empresa en cada fila | Se lee una vez (AUD-72, #243) |
| El canal de avisos se caía solo al rato de no tener mensajes: 99 veces en 15 minutos con 30 personas. Cada caída volvía a pedir todo | La conexión espera más que el canal (AUD-80, #257) |
| El paquete sin señal pesa unos 600 KB y casi todo es el catálogo, que rara vez cambia. Era lo que más ocupaba el procesador | El celular lo baja solo si cambió: 1 KB (AUD-81, #261) |
| La app cerraba las conexiones quietas a los 5 segundos: 12 de 17.302 peticiones fallaron por eso | Las mantiene 75 segundos (AUD-82, #262) |

Se comparó también el pool de DigitalOcean (PgBouncer) con el de la app, en el mismo computador. El de la app atendió entre 1,2 y 2,4 veces más peticiones por segundo.

## Si en DigitalOcean no alcanza

En este orden, midiendo después de cada paso:

1. Pasar la app a **2 GiB**. Tiene costo y lo aprueba ILUX (D24).
2. Pasar PostgreSQL a 2 GiB, que da más conexiones, y subir `SCM_BD_CONEXIONES`.
3. Generar los PDF y los Excel en un proceso aparte.

## Cómo repetirla

Necesita Docker, bash (en Windows, Git Bash) y Python 3.12. No uses el computador mientras corre: cambia los tiempos.

```bash
python -m venv venv-carga && venv-carga/bin/pip install -r scripts/carga/requirements.txt    # Windows: venv-carga/Scripts/pip
LOCUST=venv-carga/bin/locust scripts/carga/correr.sh 50 15 artefactos/carga-50               # Windows: venv-carga/Scripts/locust
```

Levanta sus propios contenedores (`scm_carga_*`), los llena con datos inventados, mide, revisa los datos y los borra. En la carpeta quedan los tiempos (`locust_stats.csv`), un informe para abrir en el navegador (`informe.html`), la CPU y la memoria (`recursos.csv`) y la revisión (`consistencia.txt`).

`PAUSA=4-12` hace que cada persona trabaje sin descanso, para buscar el límite. El ritmo normal se mide con `PAUSA=300-600 RAFAGAS=9999 CALENTAR=180 scripts/carga/correr.sh 50 11 <carpeta>`: sin envíos de golpe y sin contar los 3 primeros minutos, mientras todos entran.

### En el entorno de pruebas de DigitalOcean

**Nunca contra producción.** El programa se niega a correr contra una dirección que no sea local si no se la das dos veces, a propósito:

```bash
export ENTORNO_DE_PRUEBAS=https://<dirección del entorno de pruebas>  CLAVE_ADMIN='<la del administrador de pruebas>'
venv-carga/bin/locust -f scripts/carga/locustfile.py --headless --host "$ENTORNO_DE_PRUEBAS" -u 50 -r 0.4 -t 17m --csv carga-50
```

Antes: base con `datos_sinteticos`, y avisar al equipo. `-r 0.4` hace que entren 24 personas por minuto: con más, el límite de 30 ingresos por minuto desde una misma red las rechaza. CPU, memoria y conexiones se miran en el panel. Al terminar, borra la base de pruebas: quedan usuarios «carga-…».
