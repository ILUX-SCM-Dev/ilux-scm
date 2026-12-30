"""Reglas de la configuración de la empresa (#63). Solo el administrador la cambia y cada cambio va a la bitácora."""

from io import BytesIO

from django.core.exceptions import ValidationError
from django.db import transaction
from PIL import Image, UnidentifiedImageError
from rest_framework import status
from rest_framework.exceptions import APIException

from auditoria.models import Registro
from auditoria.servicios import diferencias, instantanea, registrar
from cuentas.permisos import exigir

from .models import Empresa, Unidad

CAMPOS_EMPRESA = [
    "nombre",
    "nit",
    "direccion",
    "telefono",
    "correo",
    "color_principal",
    "formato_remision_codigo",
    "formato_remision_version",
    "formato_remision_vigencia",
    "formato_solicitud_codigo",
    "formato_solicitud_version",
    "formato_solicitud_vigencia",
    "formato_recepcion_codigo",
    "formato_recepcion_version",
    "formato_recepcion_vigencia",
    "prefijo_solicitud",
    "digitos_remision",
    "solicitud_reinicia_anual",
    "aprobacion_cliente_con_cotizacion",
    "remision_manual",
    "sesion_horas",
]
CAMPOS_UNIDAD = ["codigo", "nombre", "admite_decimales", "activa"]

LOGO_MAX_BYTES = 512 * 1024
LOGO_MAX_LADO = 2000
LOGO_TIPOS = {"PNG": "image/png", "JPEG": "image/jpeg"}
TINTA = "#1C1B1B"  # color del texto sobre el color principal (src/styles.css)
CONTRASTE_MINIMO = 4.5


class Conflicto(APIException):
    """Otra persona cambió el mismo dato antes (versión vieja). La pantalla recarga y avisa."""

    status_code = status.HTTP_409_CONFLICT
    default_detail = "Alguien más cambió esta información. Recarga para ver lo último."
    default_code = "version"


def _luminancia(hex_color):
    def canal(c):
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    h = hex_color.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * canal(r) + 0.7152 * canal(g) + 0.0722 * canal(b)


def contraste(a, b):
    la, lb = sorted((_luminancia(a), _luminancia(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


@transaction.atomic
def actualizar_empresa(usuario, datos, version, request=None):
    """Cambia los campos de `datos` (solo los de CAMPOS_EMPRESA). `version` es la que tenía la pantalla."""
    exigir(usuario, "configuracion.gestionar")
    e = Empresa.objects.select_for_update().get_or_create(pk=1)[0]
    if version is None or int(version) != e.version:
        raise Conflicto()
    antes = instantanea(e, CAMPOS_EMPRESA)
    for campo, valor in datos.items():
        if campo in CAMPOS_EMPRESA:
            setattr(e, campo, valor)
    e.color_principal = (e.color_principal or "").upper()
    e.prefijo_solicitud = (e.prefijo_solicitud or "").strip().upper()
    e.full_clean(exclude=["logo"])
    if contraste(e.color_principal, TINTA) < CONTRASTE_MINIMO:
        raise ValidationError(
            {"color_principal": "Ese color es muy oscuro: el texto de los botones no se leería. Usa uno más claro."}
        )
    cambios = diferencias(antes, instantanea(e, CAMPOS_EMPRESA))
    if not cambios:
        return e
    e.version += 1
    e.save()
    registrar(Registro.Accion.CONFIGURAR, usuario=usuario, objeto=e, cambios=cambios, request=request)
    return e


@transaction.atomic
def poner_logo(usuario, archivo, request=None):
    """Guarda el logo (PNG o JPEG, hasta 512 KB y 2000 px por lado) después de comprobar que es una imagen."""
    exigir(usuario, "configuracion.gestionar")
    contenido = archivo.read(LOGO_MAX_BYTES + 1)
    if len(contenido) > LOGO_MAX_BYTES:
        raise ValidationError({"logo": "El logo pesa más de 512 KB. Exporta uno más liviano."})
    try:
        img = Image.open(BytesIO(contenido))
        img.verify()
        formato = img.format
        ancho, alto = img.size
    except Image.DecompressionBombError:  # de medidas exageradas: ni se abre (AUD-130)
        raise ValidationError({"logo": f"El logo mide más de {LOGO_MAX_LADO} px por lado."}) from None
    except (UnidentifiedImageError, OSError, SyntaxError):
        raise ValidationError({"logo": "El archivo no es una imagen válida."}) from None
    if formato not in LOGO_TIPOS:
        raise ValidationError({"logo": "El logo debe ser PNG o JPEG."})
    if max(ancho, alto) > LOGO_MAX_LADO:
        raise ValidationError({"logo": f"El logo mide más de {LOGO_MAX_LADO} px por lado."})
    e = Empresa.objects.select_for_update().get_or_create(pk=1)[0]
    e.logo, e.logo_tipo = contenido, LOGO_TIPOS[formato]
    e.version += 1
    e.save()
    registrar(
        Registro.Accion.CONFIGURAR,
        usuario=usuario,
        objeto=e,
        cambios={"logo": ["", f"{formato} {ancho}x{alto}, {len(contenido) // 1024} KB"]},
        request=request,
    )
    return e


@transaction.atomic
def aplicar_identidad(usuario, datos, logo=None, solo_si_falta=False):
    """Pone los datos y el logo de una sola vez, al instalar o al recrear la base (AUD-90). Devuelve si cambió algo.

    `solo_si_falta`: solo sobre una empresa sin nombre y sin logo, y sin tocar los campos que alguien ya llenó.
    """
    exigir(usuario, "configuracion.gestionar")
    e = Empresa.objects.select_for_update().get_or_create(pk=1)[0]
    if solo_si_falta:
        if e.falta_identidad != ["nombre", "logo"]:
            return False
        inicial = Empresa()
        datos = {k: v for k, v in datos.items() if getattr(e, k) == getattr(inicial, k)}
    antes = e.version
    if datos:
        e = actualizar_empresa(usuario, datos, e.version)
    if logo is not None:
        e = poner_logo(usuario, logo)
    return e.version != antes


@transaction.atomic
def quitar_logo(usuario, request=None):
    exigir(usuario, "configuracion.gestionar")
    e = Empresa.objects.select_for_update().get_or_create(pk=1)[0]
    if not e.logo:
        return e
    e.logo, e.logo_tipo = None, ""
    e.version += 1
    e.save()
    registrar(Registro.Accion.CONFIGURAR, usuario=usuario, objeto=e, cambios={"logo": ["sí", ""]}, request=request)
    return e


@transaction.atomic
def guardar_unidad(usuario, datos, unidad=None, request=None):
    """Crea (unidad=None) o modifica una unidad. Las unidades no se borran: se desactivan."""
    exigir(usuario, "configuracion.gestionar")
    nueva = unidad is None
    u = Unidad() if nueva else Unidad.objects.select_for_update().get(pk=unidad.pk)
    antes = {} if nueva else instantanea(u, CAMPOS_UNIDAD)
    for campo, valor in datos.items():
        if campo in CAMPOS_UNIDAD and not (campo == "codigo" and not nueva):  # el código no cambia: lo usa el catálogo
            setattr(u, campo, valor)
    u.codigo = (u.codigo or "").strip().upper()
    u.nombre = (u.nombre or "").strip()
    if nueva and Unidad.objects.filter(codigo=u.codigo).exists():  # el de Django: «un/a unidad con este/a codigo»
        raise ValidationError({"codigo": "Ya existe una unidad con ese código."})
    u.full_clean()
    if not nueva and not u.activa:
        from catalogo.models import Material

        en_uso = Material.objects.filter(unidad=u.codigo, activo=True).count()
        if en_uso:
            cuantos = "1 ítem activo" if en_uso == 1 else f"{en_uso} ítems activos"
            raise ValidationError(
                {
                    "activa": f"No se puede desactivar: hay {cuantos} del catálogo con esta unidad. "
                    "Primero cámbiales la unidad o archívalos."
                }
            )
    cambios = diferencias(antes, instantanea(u, CAMPOS_UNIDAD))
    if not cambios:
        return u
    u.save()
    accion = Registro.Accion.CREAR if nueva else Registro.Accion.MODIFICAR
    registrar(accion, usuario=usuario, objeto=u, cambios=cambios, request=request)
    return u
