"""Los filtros del historial de remisiones, en un solo sitio (D32, AUD-110). Los usan la lista y el tablero de la
directora, como `solicitudes.filtros`. Los días son de Colombia (TIME_ZONE)."""

from django.db.models import Q
from django.db.models.functions import Coalesce, TruncDate
from django.db.models.lookups import GreaterThanOrEqual, LessThanOrEqual

from .models import Remision

R = Remision.Estado


def momento_recibida():
    """La hora de la firma en el celular o, si no la trae, la de llegada: la regla del PDF y del Excel."""
    return Coalesce("recepcion__firmada_en_dispositivo", "recepcion__recibida_en")


def condicion(p):
    c = Q()
    if p.get("solicitud"):
        c &= Q(solicitud_id=p["solicitud"])
    if p.get("estado"):
        c &= Q(estado__in=p["estado"])
    if p.get("generadas"):  # historial (#46): sin las que siguen en preparación
        c &= ~Q(estado=R.EN_PREPARACION)
    q = (p.get("q") or "").strip()
    if q:
        texto = (
            Q(solicitud__numero__icontains=q)
            | Q(proyecto__nombre__icontains=q)
            | Q(conductor__icontains=q)
            | Q(cliente__nombre__icontains=q)  # #171: también por cliente y por quién recibió
            | Q(recepcion__receptor__first_name__icontains=q)
            | Q(recepcion__receptor__last_name__icontains=q)
        )
        if q.isdecimal():  # isdigit() acepta «²», que int() no puede leer (AUD-69)
            texto |= Q(numero=int(q))
        c &= texto
    if p.get("proyecto"):
        c &= Q(proyecto_id=p["proyecto"])
    if p.get("cliente"):  # el que quedó copiado en la remisión (D21)
        c &= Q(cliente_id=p["cliente"])
    if p.get("receptor"):
        c &= Q(recepcion__receptor_id=p["receptor"])
    for pre, campo in (("", "generada_en"), ("anulada_", "anulada_en")):
        if p.get(pre + "desde"):
            c &= Q(**{f"{campo}__date__gte": p[pre + "desde"]})
        if p.get(pre + "hasta"):
            c &= Q(**{f"{campo}__date__lte": p[pre + "hasta"]})
    if p.get("recibida_desde"):
        c &= Q(GreaterThanOrEqual(TruncDate(momento_recibida()), p["recibida_desde"]))
    if p.get("recibida_hasta"):
        c &= Q(LessThanOrEqual(TruncDate(momento_recibida()), p["recibida_hasta"]))
    return c
