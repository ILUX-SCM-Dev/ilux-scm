"""Preparar el despacho (#40, §7.2, D5): la copia de trabajo de almacén.

- Se crea desde una solicitud Autorizada o En proceso de despacho; la solicitud pasa a En proceso de despacho en la
  misma transacción (contrato con la etapa 3, docs/diseno/02-estados.md).
- Lleva lo que falta por enviar: lo pedido menos lo enviado en las remisiones ya generadas (#42).
- Almacén cambia cantidades, agrega y quita elementos sin justificar (D5); la solicitud original no se toca.
- Una sola preparación abierta por solicitud: si ya hay una, se sigue en esa (dos personas de almacén no preparan
  la misma solicitud a la vez).
- Descartar una preparación la borra (no tiene número). Si era lo único que tenía la solicitud, vuelve a Autorizada.
- Todo requiere conexión (D11); cada cambio queda en la bitácora y avisa a almacén para refrescar pantallas.
"""

from collections import OrderedDict
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from rest_framework import status
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError

from auditoria.models import Registro
from auditoria.servicios import registrar
from configuracion.servicios import Conflicto
from cuentas.permisos import ALMACEN, puede
from notificaciones.eventos import publicar
from solicitudes import servicios as sol_servicios
from solicitudes.models import Solicitud

from .models import ElementoRemision, Remision, VersionRemision

R = Remision.Estado
S = Solicitud.Estado
PREPARABLES = {S.AUTORIZADA, S.EN_PROCESO_DESPACHO}
ENVIADAS = {R.GENERADA, R.DESPACHADA, R.PENDIENTE_ENTREGA, R.RECIBIDA, R.RECIBIDA_NOVEDADES}
MAX_ELEMENTOS = 300


class EstadoRemision(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "estado"

    def __init__(self, rem, accion):
        super().__init__(
            {"detail": f"No se puede {accion}: la remisión está «{rem.get_estado_display()}».", "codigo": "estado"}
        )


def _exigir(usuario):
    if not puede(usuario, "remision.preparar"):
        raise PermissionDenied("Solo almacén prepara el despacho.")


def _version(rem, version):
    if version is None:
        raise ValidationError({"version": ["Falta la versión de la preparación que estabas viendo."]})
    if int(version) != rem.version:
        raise Conflicto()


def _bloquear(rem):
    return Remision.objects.select_for_update().get(pk=rem.pk)


def _texto(material, cantidad, observacion=""):
    obs = f" ({observacion})" if observacion else ""
    return f"{material.codigo} × {Decimal(cantidad).normalize():f}{obs}"


def _foto(version):
    return [_texto(e.material, e.cantidad, e.observacion) for e in version.elementos.select_related("material")]


def _avisar(rem):
    # Refresco para almacén (bandeja y pantallas de preparación abiertas); no se guarda como notificación
    publicar("remision.cambio", rem.pk, perfiles=[ALMACEN])


def pendientes(sol):
    """Lo que falta por enviar de cada material: lo pedido menos lo enviado en remisiones ya generadas (no anuladas).
    Devuelve {material_id: (material, pedido, pendiente)} en el orden de la solicitud."""
    enviado = dict(
        ElementoRemision.objects.filter(
            version__remision__solicitud=sol,
            version__remision__estado__in=ENVIADAS,
            version__numero=1,  # la vigente cuando haya versiones (#44) se resuelve allí
        )
        .values_list("material_id")
        .annotate(total=Sum("cantidad"))
    )
    resultado = OrderedDict()
    for e in sol.elementos.select_related("material").order_by("orden", "id"):
        ya = resultado.get(e.material_id)
        pedido = e.cantidad + (ya[1] if ya else 0)
        resultado[e.material_id] = (e.material, pedido, None)
    for mid, (m, pedido, _) in resultado.items():
        resultado[mid] = (m, pedido, max(pedido - enviado.get(mid, Decimal(0)), Decimal(0)))
    return resultado


@transaction.atomic
def preparar(usuario, sol, request=None):
    """Abre (o retoma) la preparación del despacho de una solicitud. Devuelve (remision, creada)."""
    _exigir(usuario)
    sol = sol_servicios._bloquear(sol)  # ordena esto frente a cancelar y a otra preparación (AUD-23)
    if sol.estado not in PREPARABLES:
        raise sol_servicios.EstadoInvalido(sol, "despachar")
    abierta = sol.remisiones.filter(estado=R.EN_PREPARACION).first()
    if abierta:
        return abierta, False
    sol_servicios.iniciar_despacho(sol, usuario)
    sol.refresh_from_db()
    rem = Remision.objects.create(
        solicitud=sol,
        proyecto_id=sol.proyecto_id,
        cliente_id=sol.cliente_id,
        creada_por=usuario,
    )
    v = VersionRemision.objects.create(remision=rem, numero=1, creada_por=usuario)
    elementos = [
        ElementoRemision(version=v, material=m, cantidad=pendiente, orden=i)
        for i, (m, _, pendiente) in enumerate(pendientes(sol).values())
        if pendiente > 0
    ]
    ElementoRemision.objects.bulk_create(elementos)
    registrar(
        Registro.Accion.CREAR,
        usuario=usuario,
        objeto=rem,
        objeto_texto=f"Preparación de {sol.numero}",
        cambios={"solicitud": sol.numero, "elementos": [None, _foto(v)]},
        detalle="Preparación del despacho",
        request=request,
    )
    _avisar(rem)
    return rem, True


def _validar(elementos, antes):
    """Cantidad > 0 (entera si la unidad no admite decimales), sin repetidos; un material archivado solo si ya
    estaba en la copia de trabajo."""
    if len(elementos) > MAX_ELEMENTOS:
        raise ValidationError({"elementos": [f"Máximo {MAX_ELEMENTOS} elementos por remisión."]})
    errores, vistos = {}, set()
    for i, el in enumerate(elementos):
        m, cant = el["material"], el["cantidad"]
        if m.pk in vistos:
            errores[i] = f"{m.codigo} está repetido: deja una sola fila."
        elif cant <= 0:
            errores[i] = "La cantidad debe ser mayor que cero."
        elif not m.admite_decimales and cant != cant.to_integral_value():
            errores[i] = f"{m.codigo}: la unidad {m.unidad} no admite decimales."
        elif not m.activo and m.pk not in antes:
            errores[i] = f"{m.codigo} está archivado en el catálogo."
        vistos.add(m.pk)
    if errores:
        raise ValidationError({"elementos": {str(k): [v] for k, v in errores.items()}})


@transaction.atomic
def editar(usuario, rem, elementos, version=None, request=None):
    """Reemplaza lo que va en la preparación (D5: sin justificar cada cambio)."""
    _exigir(usuario)
    rem = _bloquear(rem)
    _version(rem, version)
    if rem.estado != R.EN_PREPARACION:
        raise EstadoRemision(rem, "editar")
    v = rem.versiones.get(numero=1)
    actuales = {e.material_id for e in v.elementos.all()}
    _validar(elementos, actuales)
    antes = _foto(v)
    v.elementos.all().delete()
    ElementoRemision.objects.bulk_create(
        [
            ElementoRemision(
                version=v,
                material=el["material"],
                cantidad=el["cantidad"],
                observacion=el.get("observacion", ""),
                orden=i,
            )
            for i, el in enumerate(elementos)
        ]
    )
    despues = _foto(v)
    rem.version += 1
    rem.save(update_fields=["version", "actualizada_en"])
    if antes != despues:
        registrar(
            Registro.Accion.MODIFICAR,
            usuario=usuario,
            objeto=rem,
            objeto_texto=f"Preparación de {rem.solicitud.numero}",
            cambios={"elementos": [antes, despues]},
            detalle="Preparación del despacho",
            request=request,
        )
    _avisar(rem)
    return rem


@transaction.atomic
def descartar(usuario, rem, version=None, request=None):
    """Borra una preparación (no tiene número). Si la solicitud no tiene otra remisión, vuelve a Autorizada."""
    _exigir(usuario)
    sol = sol_servicios._bloquear(rem.solicitud)  # mismo orden de bloqueo que preparar: solicitud y luego remisión
    rem = _bloquear(rem)
    _version(rem, version)
    if rem.estado != R.EN_PREPARACION:
        raise EstadoRemision(rem, "descartar")
    texto = f"Preparación de {sol.numero}"
    pk = rem.pk
    registrar(
        Registro.Accion.ELIMINAR,
        usuario=usuario,
        objeto=rem,
        objeto_texto=texto,
        cambios={"elementos": [_foto(rem.versiones.get(numero=1)), None]},
        detalle="Preparación descartada",
        request=request,
    )
    rem.delete()
    if not sol.remisiones.exists():
        sol = sol_servicios.volver_a_autorizada(sol, usuario, detalle="Se descartó la preparación del despacho")
    publicar("remision.cambio", pk, perfiles=[ALMACEN])
    return sol
