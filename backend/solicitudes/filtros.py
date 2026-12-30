"""Los filtros de las listas de solicitudes, en un solo sitio (D32, AUD-110).

`condicion(p)` recibe los parámetros ya validados y devuelve un Q. Lo usan la lista y el tablero de la directora: así la
cifra del tablero y el total de la lista que abre no pueden decir cosas distintas. Los días son de Colombia (TIME_ZONE).
"""

import datetime

from django.db.models import Exists, Q
from django.utils import timezone

from .historia import cambios_a
from .models import Solicitud

E = Solicitud.Estado
# Enviadas y sin terminar, en el orden real del flujo (02-estados). Un borrador es privado de quien lo escribe
EN_CURSO = [
    E.EN_REVISION,
    E.DEVUELTA,
    E.PENDIENTE_APROBACION_CLIENTE,
    E.PENDIENTE_AUTORIZACION,
    E.AUTORIZADA,
    E.EN_PROCESO_DESPACHO,
]
DIAS_POR_VENCER = 2


def _dias(campo, desde, hasta):
    c = Q()
    if desde:
        c &= Q(**{f"{campo}__date__gte": desde})
    if hasta:
        c &= Q(**{f"{campo}__date__lte": hasta})
    return c


def condicion(p):
    c = Q()
    if p.get("estado"):
        c &= Q(estado__in=p["estado"])
    if p.get("proyecto"):
        c &= Q(proyecto_id=p["proyecto"])
    if p.get("cliente"):  # el de la copia al enviar o, en borrador, el del proyecto (como el consolidado, #53)
        c &= Q(cliente_id=p["cliente"]) | Q(cliente__isnull=True, proyecto__cliente_id=p["cliente"])
    if p.get("cotizacion"):  # con o sin la casilla Cotización (D2)
        c &= Q(tipo_cotizacion=p["cotizacion"] == "1")
    if p.get("vence"):  # se necesitan en los próximos días, o ya se pasó la fecha, y siguen sin terminar
        limite = timezone.localdate() + datetime.timedelta(days=DIAS_POR_VENCER)
        c &= Q(estado__in=EN_CURSO, fecha_requerida__lte=limite)
    c &= _dias("creada_en", p.get("desde"), p.get("hasta"))
    c &= _dias("enviada_en", p.get("enviada_desde"), p.get("enviada_hasta"))
    for clave, estado in (("remisionada", E.REMISIONADA), ("cancelada", E.CANCELADA)):
        cuando = _dias("fecha", p.get(f"{clave}_desde"), p.get(f"{clave}_hasta"))
        if cuando:
            c &= Q(Exists(cambios_a(estado).filter(cuando)), estado=estado)
    numero = (p.get("numero") or "").strip()
    if numero:
        c &= Q(numero__icontains=numero)
    q = (p.get("q") or "").strip()
    if q:
        c &= (
            Q(numero__icontains=q)
            | Q(proyecto__nombre__icontains=q)
            | Q(cliente__nombre__icontains=q)
            | Q(proyecto__cliente__nombre__icontains=q)
            | Q(solicitante__first_name__icontains=q)
            | Q(solicitante__last_name__icontains=q)
        )
    return c
