"""Consulta de la bitácora (§12, #54). Solo lectura: aquí nada escribe en `Registro`, y consultar no queda registrado.

La regla de quién consulta vive aquí (capa de servicios): `bitacora.ver` (Líder, Director y Administrador, matriz de
docs/diseno/03-permisos.md). La API y la pantalla la repiten como comodidad.
"""

from django.db.models import Q

from cuentas.permisos import exigir

from .models import Registro


def _exigir(usuario):
    exigir(usuario, "bitacora.ver", "Tu perfil no consulta la bitácora.")


def historial(usuario, *objetos):
    """Línea de tiempo de uno o varios objetos (#165): sus registros, del más viejo al más nuevo. Un objeto `None` se
    ignora (por ejemplo, una remisión que todavía no tiene recepción)."""
    _exigir(usuario)
    filtro = Q(pk__in=[])
    for o in objetos:
        if o is not None:
            filtro |= Q(modelo=o._meta.label, objeto_id=str(o.pk))
    return Registro.objects.filter(filtro).select_related("usuario").order_by("fecha", "id")


def nombre_de(r):
    if r.usuario is None:
        return r.usuario_texto or "Sistema"
    return r.usuario.get_full_name() or r.usuario.username


def fila(r):
    """Lo que ve la pantalla de cada registro en el historial de un documento. Sin IP ni dispositivo: eso queda para
    la bitácora general (#166)."""
    return {
        "fecha": r.fecha,
        "usuario_nombre": nombre_de(r),
        "accion": r.accion,
        "accion_nombre": r.get_accion_display(),
        "cambios": r.cambios,
        "detalle": r.detalle,
    }
