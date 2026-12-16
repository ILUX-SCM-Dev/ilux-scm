"""Reglas de proyectos y clientes (#65). Todo cambio pasa por aquí: permiso, bitácora y aviso en vivo."""

from django.db import transaction
from rest_framework.exceptions import ValidationError

from auditoria.models import Registro
from auditoria.servicios import diferencias, instantanea, registrar
from cuentas.permisos import exigir
from notificaciones.eventos import publicar

from .models import Cliente, Proyecto

CAMPOS = {
    Cliente: ["nombre", "nit", "archivado"],
    Proyecto: ["nombre", "codigo", "cliente", "archivado"],
}


def _validar(obj):
    if isinstance(obj, Proyecto) and not obj.archivado and obj.cliente.archivado:
        raise ValidationError({"cliente": ["El cliente está archivado: reactívalo o elige otro."]})
    if isinstance(obj, Cliente) and obj.archivado and obj.pk and obj.proyectos.filter(archivado=False).exists():
        raise ValidationError(
            {"archivado": ["Este cliente tiene proyectos activos: archívalos primero o cámbialos de cliente."]}
        )


@transaction.atomic
def guardar(usuario, serializer, request=None):
    """Crea o edita un cliente o proyecto. Archivar es archivado=True: nada con historial se borra (D21)."""
    exigir(usuario, "proyectos.gestionar")
    modelo = serializer.Meta.model
    campos = CAMPOS[modelo]
    nuevo = serializer.instance is None
    # Se lee de la base: la validación de DRF ya pudo cambiar los atributos de serializer.instance
    antes = None if nuevo else instantanea(modelo.objects.get(pk=serializer.instance.pk), campos)
    extra = {"creado_por": usuario} if nuevo and modelo is Proyecto else {}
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
