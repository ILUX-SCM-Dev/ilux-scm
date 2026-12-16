"""Números de solicitud y de remisión (#22, D7, D9). Solo el servidor los asigna (D11: sin señal es "Provisional").

numero = siguiente(Consecutivo.Tipo.REMISION)        # dentro de la transacción que guarda la remisión
texto = formato_remision(numero)                      # "5121"
anio, n = siguiente_solicitud()                       # (2027, 1)
texto = formato_solicitud(anio, n)                    # "SOL-2027-0001"
"""

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from auditoria.models import Registro
from auditoria.servicios import registrar
from cuentas.permisos import exigir

from .models import Consecutivo, Empresa


def _fila(tipo, anio):
    """La fila de la serie, bloqueada hasta el final de la transacción. Si no existe la crea sin carreras."""
    try:
        with transaction.atomic():
            Consecutivo.objects.get_or_create(tipo=tipo, anio=anio)
    except IntegrityError:  # otro proceso la creó al mismo tiempo: ya existe
        pass
    return Consecutivo.objects.select_for_update().get(tipo=tipo, anio=anio)


def _anio_solicitud(empresa, fecha=None):
    if not empresa.solicitud_reinicia_anual:
        return 0
    return (timezone.localdate(fecha) if fecha else timezone.localdate()).year


def siguiente(tipo, anio=0):
    """Toma el siguiente número de la serie. Debe llamarse dentro de una transacción (la fila queda bloqueada
    hasta que termine: si la transacción falla, el número no se gasta)."""
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError("siguiente() debe llamarse dentro de transaction.atomic().")
    fila = _fila(tipo, anio)
    fila.ultimo += 1
    fila.save(update_fields=["ultimo"])
    return fila.ultimo


def siguiente_remision():
    return siguiente(Consecutivo.Tipo.REMISION)


def siguiente_solicitud(fecha=None):
    """(año de la serie, número). El año es 0 si la empresa no reinicia la numeración cada año."""
    anio = _anio_solicitud(Empresa.actual(), fecha)
    return anio, siguiente(Consecutivo.Tipo.SOLICITUD, anio)


def formato_remision(numero, empresa=None):
    if numero is None:
        return None
    e = empresa or Empresa.actual()
    return f"{numero:0{e.digitos_remision}d}"


def formato_solicitud(anio, numero, empresa=None):
    e = empresa or Empresa.actual()
    return f"{e.prefijo_solicitud}-{anio}-{numero:04d}" if anio else f"{e.prefijo_solicitud}-{numero:05d}"


def estado(empresa=None):
    """Lo que muestra el panel: el próximo número de cada serie."""
    e = empresa or Empresa.actual()
    anio = _anio_solicitud(e)
    sol = Consecutivo.objects.filter(tipo=Consecutivo.Tipo.SOLICITUD, anio=anio).first()
    rem = Consecutivo.objects.filter(tipo=Consecutivo.Tipo.REMISION, anio=0).first()
    prox_sol = (sol.ultimo if sol else 0) + 1
    prox_rem = (rem.ultimo if rem else 0) + 1
    return {
        "solicitud": {"siguiente": prox_sol, "texto": formato_solicitud(anio, prox_sol, e), "anio": anio},
        "remision": {"siguiente": prox_rem, "texto": formato_remision(prox_rem, e)},
    }


@transaction.atomic
def fijar_siguiente(usuario, tipo, siguiente_numero, request=None):
    """El administrador fija el próximo número (por ejemplo, el de la remisión de papel vigente el día del
    lanzamiento, D9). Solo hacia adelante: nunca se puede volver a un número ya usado (D7)."""
    exigir(usuario, "consecutivos.fijar")
    if tipo not in Consecutivo.Tipo.values:
        raise ValidationError({"tipo": "Serie desconocida."})
    try:
        siguiente_numero = int(siguiente_numero)
    except (TypeError, ValueError):
        raise ValidationError({"siguiente": "Escribe un número entero."}) from None
    anio = _anio_solicitud(Empresa.actual()) if tipo == Consecutivo.Tipo.SOLICITUD else 0
    fila = _fila(tipo, anio)
    if siguiente_numero <= fila.ultimo + 1:
        raise ValidationError(
            {"siguiente": f"Solo hacia adelante: el próximo número ya es {fila.ultimo + 1}; escribe uno mayor."}
        )
    if siguiente_numero > 99_999_999:
        raise ValidationError({"siguiente": "Número demasiado grande."})
    antes = fila.ultimo + 1
    fila.ultimo = siguiente_numero - 1
    fila.save(update_fields=["ultimo"])
    registrar(
        Registro.Accion.CONFIGURAR,
        usuario=usuario,
        objeto=fila,
        cambios={"siguiente": [antes, siguiente_numero]},
        detalle=f"Próximo número de {fila.get_tipo_display().lower()} fijado por el administrador",
        request=request,
    )
    return estado()
