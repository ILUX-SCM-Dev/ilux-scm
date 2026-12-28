"""El historial de estados de una solicitud, leído de la bitácora (AUD-107).

Cada cambio de estado queda allí en la misma transacción (`servicios._cambiar`), con el nombre del estado anterior y el
nuevo. `actualizada_en` no sirve para esto: cambia con cualquier edición.
"""

from django.db.models import CharField, OuterRef
from django.db.models.functions import Cast

from auditoria.models import Registro

from .models import Solicitud


def cambios_a(*estados):
    """Los cambios de estado de la solicitud de la consulta de afuera, para usar con Exists o Subquery. Con `estados`,
    solo los que la llevaron a uno de ellos."""
    qs = Registro.objects.filter(
        modelo=Solicitud._meta.label,
        objeto_id=Cast(OuterRef("pk"), CharField()),
        accion=Registro.Accion.CAMBIAR_ESTADO,
    )
    return qs.filter(cambios__estado__1__in=[e.label for e in estados]) if estados else qs
