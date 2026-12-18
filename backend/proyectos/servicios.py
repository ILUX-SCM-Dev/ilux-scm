"""Reglas de proyectos y clientes (#65). Todo cambio pasa por aquí: permiso, bitácora y aviso en vivo."""

from django.db import transaction
from rest_framework.exceptions import ValidationError

from auditoria.models import Registro
from auditoria.servicios import diferencias, instantanea, registrar, tiene_historial
from configuracion.servicios import Conflicto
from cuentas.permisos import exigir
from notificaciones.eventos import publicar

from .models import Cliente, Proyecto

CAMPOS = {
    Cliente: ["nombre", "nit", "archivado"],
    Proyecto: ["nombre", "codigo", "cliente", "archivado"],
}


def _validar(obj):
    if isinstance(obj, Proyecto):
        # Se bloquea la fila del cliente: si otra persona lo archiva al mismo tiempo, una de las dos espera y ve el
        # dato ya guardado. Archivar un cliente también la bloquea (la actualiza), así que no se cruzan
        obj.cliente = Cliente.objects.select_for_update().get(pk=obj.cliente_id)
    if isinstance(obj, Proyecto) and not obj.archivado and obj.cliente.archivado:
        raise ValidationError({"cliente": ["El cliente está archivado: reactívalo o elige otro."]})
    if isinstance(obj, Cliente) and obj.archivado and obj.pk and obj.proyectos.filter(archivado=False).exists():
        raise ValidationError(
            {"archivado": ["Este cliente tiene proyectos activos: archívalos primero o cámbialos de cliente."]}
        )


@transaction.atomic
def guardar(usuario, serializer, request=None, version=None):
    """Crea o edita un cliente o proyecto. Archivar es archivado=True: nada con historial se borra (D21).

    Al editar se exige la `version` que tenía la pantalla (AUD-07): con otra, 409 `version` y no cambia nada."""
    exigir(usuario, "proyectos.gestionar")
    modelo = serializer.Meta.model
    campos = CAMPOS[modelo]
    nuevo = serializer.instance is None
    extra = {}
    antes = None
    if nuevo:
        if modelo is Proyecto:
            extra["creado_por"] = usuario
    else:
        # Se lee (y bloquea) de la base: la validación de DRF ya pudo cambiar los atributos de serializer.instance
        actual = modelo.objects.select_for_update().get(pk=serializer.instance.pk)
        try:
            version = int(version)
        except (TypeError, ValueError):
            raise ValidationError({"version": ["Falta la versión que estabas viendo."]}) from None
        if version != actual.version:
            raise Conflicto()
        antes = instantanea(actual, campos)
        extra["version"] = actual.version + 1
    obj = serializer.save(**extra)
    _validar(obj)
    if nuevo:
        registrar(Registro.Accion.CREAR, usuario=usuario, objeto=obj, cambios=instantanea(obj, campos), request=request)
    else:
        cambios = diferencias(antes, instantanea(obj, campos))
        if not cambios:
            return obj
        registrar(Registro.Accion.MODIFICAR, usuario=usuario, objeto=obj, cambios=cambios, request=request)
    publicar("proyectos.cambio", "*", todos=True)  # los celulares refrescan su copia (D22)
    return obj


@transaction.atomic
def eliminar(usuario, obj, request=None):
    """Ajustes 18 dic: borra un proyecto o cliente creado por error que nada usa. Con historial (solicitudes,
    remisiones, proyectos de un cliente) no se borra: 409 y se ofrece archivarlo (D21)."""
    exigir(usuario, "proyectos.gestionar")
    modelo = type(obj)
    obj = modelo.objects.select_for_update().get(pk=obj.pk)
    if tiene_historial(obj):
        que = "proyecto" if modelo is Proyecto else "cliente"
        raise Conflicto(
            f"Este {que} ya se usó (tiene solicitudes, remisiones o proyectos). "
            "Archívalo: así se conserva su historial.",
            code="con_historial",
        )
    registrar(
        Registro.Accion.ELIMINAR, usuario=usuario, objeto=obj, cambios=instantanea(obj, CAMPOS[modelo]), request=request
    )
    obj.delete()
    publicar("proyectos.cambio", "*", todos=True)
