"""Gestión de usuarios desde la app (#20, §5, D19): la líder y el administrador, sin el /admin de Django.

Reglas además de la matriz de permisos:
- La líder no crea, edita ni desactiva usuarios Líder o Administrador, ni le da esos perfiles a nadie.
- Nadie se desactiva ni se cambia el perfil a sí mismo, y no se puede quedar la empresa sin administrador activo.
- Un usuario con historial (entró, hizo, firmó o recibió algo) no se borra (D26): se desactiva. Al desactivar se
  cierran su sesión y sus conexiones en vivo. Uno creado por error y nunca usado sí se puede eliminar (18 dic).
- La cédula es opcional (18 dic, reemplaza Q7): solo la ven quienes gestionan usuarios y en la bitácora va
  enmascarada. Mientras exista el prototipo, deja a la persona como receptor (Empleado) con esa cédula.
- La V1 no envía correos: la clave temporal se muestra una vez a quien la creó y la persona la cambia al entrar.
"""

import re
import secrets

from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.models import Group
from django.contrib.sessions.models import Session
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from auditoria.models import Registro
from auditoria.servicios import diferencias, instantanea, registrar, tiene_historial
from notificaciones.eventos import cerrar_conexiones

from .models import Ficha, ficha_de
from .permisos import ADMIN, LIDER, PERFILES, exigir, perfil_de

User = get_user_model()
PERFILES_RESERVADOS = {LIDER, ADMIN}  # solo el administrador los asigna o gestiona
CAMPOS = ["username", "first_name", "last_name", "is_active"]
USUARIO_VALIDO = re.compile(r"^[a-z0-9._-]{3,30}$")
CEDULA_VALIDA = re.compile(r"^[0-9]{5,15}$")
ALFABETO = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # sin 0/O ni 1/l/I: se dicta sin errores


def clave_temporal():
    """Clave legible de 14 caracteres, por ejemplo 'k7Hq-3mPz-xR9t'. Cumple las reglas de contraseña."""
    bloque = lambda: "".join(secrets.choice(ALFABETO) for _ in range(4))  # noqa: E731
    return f"{bloque()}-{bloque()}-{bloque()}"


def enmascarar(cedula):
    return f"••••{cedula[-4:]}" if cedula else ""


def _foto(u):
    datos = instantanea(u, CAMPOS)
    datos["perfil"] = perfil_de(u)
    datos["cedula"] = enmascarar(ficha_de(u).cedula)  # nunca completa en la bitácora
    return datos


def _limpiar_cedula(cedula, u=None):
    cedula = re.sub(r"[\s.]", "", cedula or "")  # se acepta escrita con puntos o espacios: 1.036.123.456
    if not cedula:
        return ""
    if not CEDULA_VALIDA.match(cedula):
        raise ValidationError({"cedula": "Solo números, de 5 a 15 dígitos."})
    otra = Ficha.objects.filter(cedula=cedula)
    if u is not None:
        otra = otra.exclude(usuario=u)
    if otra.exists():
        raise ValidationError({"cedula": "Esa cédula ya la tiene otro usuario."})
    return cedula


def _sincronizar_receptor(u, cedula_antes=""):
    """Remisión del prototipo (hasta el #46): el usuario con cédula es un receptor disponible (Empleado). Si la cédula
    ya estaba como receptor, se reutiliza (no se duplica); si cambió, la anterior deja de ofrecerse."""
    from remisiones.models import Empleado

    cedula = ficha_de(u).cedula
    if cedula_antes and cedula_antes != cedula:
        Empleado.objects.filter(cedula=cedula_antes).update(activo=False)
    if cedula:
        Empleado.objects.update_or_create(
            cedula=cedula, defaults={"nombre": (u.get_full_name() or u.username)[:150], "activo": u.is_active}
        )


def _puede_gestionar(actor, objetivo=None, perfil_nuevo=None):
    exigir(actor, "usuarios.gestionar")
    if perfil_de(actor) == ADMIN:
        return
    if objetivo is not None and perfil_de(objetivo) in PERFILES_RESERVADOS:
        raise PermissionDenied("Solo el administrador gestiona usuarios Líder o Administrador.")
    if perfil_nuevo in PERFILES_RESERVADOS:
        raise PermissionDenied("Solo el administrador asigna los perfiles Líder o Administrador.")


def _quedaria_sin_admin(objetivo):
    """True si `objetivo` es el último administrador activo."""
    if perfil_de(objetivo) != ADMIN:
        return False
    otros = User.objects.filter(is_active=True, groups__name=ADMIN).exclude(pk=objetivo.pk)
    otros_su = User.objects.filter(is_active=True, is_superuser=True).exclude(pk=objetivo.pk)
    return not (otros.exists() or otros_su.exists())


def _poner_perfil(u, perfil):
    if perfil not in PERFILES:
        raise ValidationError({"perfil": "Perfil desconocido."})
    u.groups.remove(*Group.objects.filter(name__in=PERFILES))
    u.groups.add(Group.objects.get_or_create(name=perfil)[0])
    u.__dict__.pop("_perfiles_cache", None)  # perfil_de() vuelve a leer los grupos


def cerrar_sesiones(u):
    """Borra las sesiones abiertas del usuario y cierra sus WebSocket (después del commit)."""
    for s in Session.objects.filter(expire_date__gt=timezone.now()):
        if s.get_decoded().get("_auth_user_id") == str(u.pk):
            s.delete()
    transaction.on_commit(lambda: cerrar_conexiones(u.pk))


@transaction.atomic
def crear(actor, *, username, first_name, last_name="", perfil, cedula="", request=None):
    """Crea el usuario y devuelve (usuario, clave_temporal)."""
    _puede_gestionar(actor, perfil_nuevo=perfil)
    username = (username or "").strip().lower()
    if not USUARIO_VALIDO.match(username):
        raise ValidationError({"username": "De 3 a 30 caracteres: minúsculas, números, punto, guion o guion bajo."})
    if User.objects.filter(username__iexact=username).exists():
        raise ValidationError({"username": "Ese usuario ya existe (puede estar desactivado: actívalo)."})
    if not (first_name or "").strip():
        raise ValidationError({"first_name": "Escribe el nombre."})
    cedula = _limpiar_cedula(cedula)
    clave = clave_temporal()
    u = User(username=username, first_name=first_name.strip()[:150], last_name=(last_name or "").strip()[:150])
    u.set_password(clave)
    u.save()
    _poner_perfil(u, perfil)
    f = ficha_de(u)
    f.debe_cambiar_clave = True
    f.cedula = cedula
    f.save()
    _sincronizar_receptor(u)
    registrar(Registro.Accion.CREAR, usuario=actor, objeto=u, cambios=_foto(u), request=request)
    return u, clave


@transaction.atomic
def editar(actor, u, *, first_name=None, last_name=None, perfil=None, cedula=None, request=None):
    _puede_gestionar(actor, objetivo=u, perfil_nuevo=perfil)
    antes = _foto(u)
    f = ficha_de(u)
    cedula_antes = f.cedula
    if cedula is not None:
        f.cedula = _limpiar_cedula(cedula, u)
        f.save(update_fields=["cedula"])
    if first_name is not None:
        if not first_name.strip():
            raise ValidationError({"first_name": "Escribe el nombre."})
        u.first_name = first_name.strip()[:150]
    if last_name is not None:
        u.last_name = last_name.strip()[:150]
    if perfil is not None and perfil != antes["perfil"]:
        if u.pk == actor.pk:
            raise ValidationError({"perfil": "No puedes cambiar tu propio perfil."})
        if antes["perfil"] == ADMIN and _quedaria_sin_admin(u):
            raise ValidationError({"perfil": "Es el único administrador activo: crea otro antes."})
        _poner_perfil(u, perfil)
    u.save()
    _sincronizar_receptor(u, cedula_antes)
    cambios = diferencias(antes, _foto(u))
    if cambios:
        registrar(Registro.Accion.MODIFICAR, usuario=actor, objeto=u, cambios=cambios, request=request)
        if "perfil" in cambios:
            cerrar_sesiones(u)  # entra de nuevo con los permisos nuevos (menú, grupos del WebSocket)
    return u


@transaction.atomic
def cambiar_estado(actor, u, activo, request=None):
    _puede_gestionar(actor, objetivo=u)
    if u.is_active == activo:
        return u
    if not activo:
        if u.pk == actor.pk:
            raise ValidationError({"is_active": "No puedes desactivarte a ti mismo."})
        if _quedaria_sin_admin(u):
            raise ValidationError({"is_active": "Es el único administrador activo: crea otro antes."})
    u.is_active = activo
    u.save(update_fields=["is_active"])
    _sincronizar_receptor(u)  # desactivado deja de ofrecerse como receptor
    registrar(
        Registro.Accion.MODIFICAR, usuario=actor, objeto=u, cambios={"is_active": [not activo, activo]}, request=request
    )
    if not activo:
        cerrar_sesiones(u)
    return u


def eliminable(u):
    return not tiene_historial(u)


@transaction.atomic
def eliminar(actor, u, request=None):
    """Borra un usuario creado por error que nunca se usó. Con historial: 409 y se ofrece desactivarlo."""
    from configuracion.servicios import Conflicto
    from remisiones.models import Empleado

    _puede_gestionar(actor, objetivo=u)
    if u.pk == actor.pk:
        raise ValidationError({"detail": "No puedes eliminarte a ti mismo."})
    if _quedaria_sin_admin(u):
        raise ValidationError({"detail": "Es el único administrador activo: crea otro antes."})
    u = User.objects.select_for_update().get(pk=u.pk)
    if tiene_historial(u):
        raise Conflicto(
            "Este usuario ya tiene historial en la app (entró, hizo o firmó algo). Desactívalo: así se conserva lo que "
            "hizo.",
            code="con_historial",
        )
    foto = _foto(u)
    cedula = ficha_de(u).cedula
    registrar(Registro.Accion.ELIMINAR, usuario=actor, objeto=u, cambios=foto, request=request)
    if cedula:
        Empleado.objects.filter(cedula=cedula).update(activo=False)
    cerrar_sesiones(u)
    u.delete()


@transaction.atomic
def restablecer_clave(actor, u, request=None):
    """Pone una clave temporal nueva, cierra las sesiones del usuario y la devuelve (se muestra una sola vez)."""
    _puede_gestionar(actor, objetivo=u)
    if u.pk == actor.pk:
        raise ValidationError({"detail": "Para tu propia clave usa 'Cambiar mi contraseña'."})
    clave = clave_temporal()
    u.set_password(clave)
    u.save(update_fields=["password"])
    f = ficha_de(u)
    f.debe_cambiar_clave = True
    f.save()
    cerrar_sesiones(u)
    registrar(Registro.Accion.MODIFICAR, usuario=actor, objeto=u, detalle="Restableció la contraseña", request=request)
    return clave


@transaction.atomic
def cambiar_mi_clave(u, actual, nueva, request=None):
    if not u.check_password(actual or ""):
        raise ValidationError({"actual": "La contraseña actual no es correcta."})
    if (actual or "") == (nueva or ""):
        raise ValidationError({"nueva": "La nueva contraseña debe ser distinta."})
    password_validation.validate_password(nueva, user=u)
    u.set_password(nueva)
    u.save(update_fields=["password"])
    f = ficha_de(u)
    f.debe_cambiar_clave = False
    f.clave_cambiada_en = timezone.now()
    f.save()
    registrar(Registro.Accion.MODIFICAR, usuario=u, objeto=u, detalle="Cambió su contraseña", request=request)
    return u
