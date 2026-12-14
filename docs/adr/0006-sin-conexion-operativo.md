# ADR 0006 — Sin conexión operativo

- Estado: Propuesta · 13 dic 2026 · Decisión D11 (falta la aceptación de ILUX, P1)

## Contexto
El 1 dic se pidió que todas las funciones sirvieran sin conexión. El 10 dic ILUX aclaró que el corte real es corto: casi todos tienen Wi-Fi y lo recuperan el mismo día, salvo el conductor y el operario en obra.

## Decisión
El modo sin conexión cubre el trabajo del operativo o ingeniero:
- Sin señal se puede: consultar el catálogo, los proyectos y las remisiones descargados; crear y editar solicitudes en cola; escanear el QR de remisiones guardadas en el celular; confirmar elementos; registrar novedades y cantidades recibidas; firmar; y sincronizar al volver la señal.
- Requieren conexión: autorizaciones, administración, despacho, remisión oficial, consecutivos, documentos definitivos y avisos en tiempo real.

Cómo: identificadores creados en el celular (UUID), cola local en IndexedDB enviada en orden y sin duplicar, números oficiales y PDF al sincronizar ("Provisional" antes), validación de cada acción en el servidor con aviso si se rechaza, copia local borrada al cerrar sesión y sesión iniciada con señal en las últimas horas.

## Consecuencias
- Hay que definir qué remisiones se descargan al celular para recibir sin señal (depende de P2).
- El pico de carga llega al final de la jornada, cuando muchos sincronizan a la vez; se mide en la prueba de carga.

## Descartado
- Sin conexión en todas las funciones: alarga la V1 y complica consecutivos, autorizaciones y conflictos sin un beneficio real.
