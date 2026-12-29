"""Recibir una remisión (#48, #49, #50). Toda la regla está aquí; la API solo traduce."""

import hashlib
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import APIException, NotFound, PermissionDenied, ValidationError

from auditoria.models import ImagenFirma, Registro
from auditoria.servicios import registrar
from catalogo.nombres import ENTERO, nombrar
from configuracion.models import unidades
from cuentas.permisos import ALMACEN, LIDER, OPERATIVO, puede
from notificaciones.eventos import publicar
from notificaciones.models import Notificacion
from remisiones.models import Remision
from solicitudes import servicios as sol_servicios

from . import documentos
from .models import Recepcion, RecepcionElemento

R = Remision.Estado
SIN_DESPACHAR = "remision.sin_despachar"
RECIBIBLES = {R.DESPACHADA, R.PENDIENTE_ENTREGA}  # Pendiente de entrega: aparece y se recibe (Q4)
N = RecepcionElemento.Resultado


class NoRecibible(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "estado"

    def __init__(self, detalle, codigo="estado"):
        super().__init__({"detail": detalle, "codigo": codigo})


def _nombre(u):
    return u.get_full_name() or u.username


def ya_recibida(rem):
    r = rem.recepcion
    cuando = timezone.localtime(r.recibida_en)  # la base guarda UTC (AUD-64)
    return NoRecibible(f"Ya la recibió {_nombre(r.receptor)} el {cuando:%d/%m/%Y a las %H:%M}.", codigo="ya_recibida")


def motivo_no_recibible(rem):
    """(código, texto) de por qué no se puede recibir, o None. Lo muestra la pantalla al escanear y lo usa la regla."""
    if rem.estado in RECIBIBLES:
        return None
    if rem.estado == R.ANULADA:
        return "anulada", "Esta remisión fue anulada: no se recibe."
    if rem.estado == R.GENERADA:  # AUD-109: decía el estado, no qué hacer
        return "estado", "Almacén todavía no la ha marcado como despachada. Avísale y vuelve a escanear."
    return "estado", f"No se puede recibir: la remisión está «{rem.get_estado_display()}»."


def comprobar_recibible(rem):
    if hasattr(rem, "recepcion"):
        raise ya_recibida(rem)
    motivo = motivo_no_recibible(rem)
    if motivo:
        raise NoRecibible(motivo[1], codigo=motivo[0])


@transaction.atomic
def avisar_sin_despachar(usuario, rem):
    """AUD-109: quien recibe escaneó una remisión que nadie marcó como despachada. Almacén recibe un solo aviso por
    remisión, aunque la escaneen varias veces."""
    if rem.estado != R.GENERADA or not puede(usuario, "remision.recibir"):
        return
    rem = Remision.objects.select_for_update().get(pk=rem.pk)  # dos escaneos a la vez: un aviso
    ya = Notificacion.objects.filter(tipo=SIN_DESPACHAR, objeto_id=str(rem.pk)).exists()
    if rem.estado == R.GENERADA and not ya:
        publicar(SIN_DESPACHAR, rem.pk, perfiles=[ALMACEN])


def datos_de_la_version(version, elementos=None):
    """{material_id: {codigo, nombre, unidad, admite_decimales}} tal como se emitió la versión (RN9, AUD-50).

    Sale de su foto (`contenido`). Lo que la foto no tenga se toma de la configuración de hoy, sin inventar el dato
    histórico: todo, en las versiones sin foto (antes de AUD-36); si la unidad de la foto admite decimales, en las que
    se emitieron antes de AUD-50. `elementos`: los de la versión, si ya se leyeron con su material."""
    foto = {e["material"]: e for e in (version.contenido or {}).get("elementos", [])}
    datos = {}
    for e in version.elementos.select_related("material") if elementos is None else elementos:
        m = e.material
        d = {c: foto.get(m.pk, {}).get(c, getattr(m, c)) for c in ("codigo", "nombre", "unidad")}
        d["admite_decimales"] = foto.get(m.pk, {}).get(
            "admite_decimales", unidades().get(d["unidad"], {}).get("admite_decimales", False)
        )
        datos[m.pk] = d
    return datos


def _resultados(version, filas):
    """Cada elemento de la versión escaneada, una sola vez, recibido o con novedad (#49). Las reglas de la unidad son
    las de esa versión, no las del catálogo de hoy (AUD-50)."""
    elementos = {e.pk: e for e in version.elementos.select_related("material")}
    datos = datos_de_la_version(version)
    # A la persona se le habla del elemento por su nombre (AUD-112)
    nombres = nombrar((pk, d["codigo"], d["nombre"]) for pk, d in datos.items())
    errores, vistos, limpias = {}, set(), []
    for i, f in enumerate(filas):
        e = elementos.get(f["elemento"])
        if e is None:
            errores[str(i)] = ["Ese elemento no es de esta remisión."]
            continue
        if e.pk in vistos:
            errores[str(i)] = ["Elemento repetido."]
            continue
        vistos.add(e.pk)
        if f["resultado"] == N.RECIBIDO:
            limpias.append((e, N.RECIBIDO, e.cantidad, ""))
            continue
        m = datos[e.material_id]
        novedad = " ".join((f.get("novedad") or "").split())
        recibido = f.get("recibido")
        if not novedad:
            errores[str(i)] = [f"{nombres[e.material_id]}: escribe qué pasó."]
        elif recibido is None:
            errores[str(i)] = [f"{nombres[e.material_id]}: escribe cuánto llegó. Si no llegó nada, escribe 0."]
        elif not m["admite_decimales"] and recibido != recibido.to_integral_value():
            errores[str(i)] = [f"{nombres[e.material_id]}: {ENTERO}."]
        else:
            limpias.append((e, N.NOVEDAD, recibido, novedad[:1000]))
    faltan = [nombres[e.material_id] for pk, e in elementos.items() if pk not in vistos]
    if faltan:
        errores["faltan"] = [f"Falta decir cómo llegó: {'; '.join(faltan)}."]
    if errores:
        raise ValidationError({"elementos": errores})
    return limpias


@transaction.atomic
def recibir(usuario, rem, *, id, version, elementos, firma, firmada_en=None, request=None):
    """Quien escanea con su sesión recibe y firma (D16). La primera firma gana (P2). Con señal o desde la cola (D11):
    si la remisión se modificó mientras tanto, se acepta lo que se firmó (la versión escaneada) y se avisa."""
    if not puede(usuario, "remision.recibir"):
        raise PermissionDenied("Solo recibe el perfil Operativo / Ingeniería.")
    rem = Remision.objects.select_for_update().get(pk=rem.pk)
    comprobar_recibible(rem)
    v = rem.versiones.defer("pdf_oficial").filter(numero=version).first()
    if v is None:
        raise ValidationError({"version": ["Esa versión de la remisión no existe."]})
    filas = _resultados(v, elementos)
    novedades = [f for f in filas if f[1] == N.NOVEDAD]
    rec = Recepcion(
        id=id,
        remision=rem,
        version=v,
        version_desactualizada=not v.vigente,
        receptor=usuario,
        receptor_nombre=_nombre(usuario),  # AUD-52: si después se edita el usuario, los documentos no cambian
        firma_sha256=hashlib.sha256(firma).hexdigest(),
        firmada_en_dispositivo=firmada_en,
        con_novedades=bool(novedades),
    )
    try:
        with transaction.atomic():
            # La imagen va en la base (D25, #156) y en el mismo punto de guardado: si otra firma ganó, no queda
            rec.imagen_firma = ImagenFirma.guardar(firma)
            rec.save(force_insert=True)
    except IntegrityError:  # otra firma llegó primero (P2)
        rem.refresh_from_db()
        raise ya_recibida(Remision.objects.get(pk=rem.pk)) from None
    RecepcionElemento.objects.bulk_create(
        RecepcionElemento(recepcion=rec, elemento=e, resultado=r, recibido=c, novedad=n) for e, r, c, n in filas
    )
    # #51 (D25, RN9): el soporte se arma ya, desde la foto de la versión firmada, y queda guardado con su huella
    documentos.guardar(rec)
    estado_antes = rem.get_estado_display()
    rem.estado = R.RECIBIDA_NOVEDADES if novedades else R.RECIBIDA
    rem.version += 1
    rem.save(update_fields=["estado", "version", "actualizada_en"])
    registrar(
        Registro.Accion.RECIBIR,
        usuario=usuario,
        objeto=rem,
        objeto_texto=f"Remisión {rem.numero_texto}",
        cambios={
            "estado": [estado_antes, rem.get_estado_display()],
            "version_firmada": v.numero,
            "firma_sha256": rec.firma_sha256,
            "soporte_sha256": rec.pdf_sha256,
            "novedades": [f"{e.material.codigo}: llegó {c} · {n}" for e, _, c, n in novedades] or None,
            "version_desactualizada": rec.version_desactualizada or None,
        },
        fecha_dispositivo=firmada_en,
        request=request,
    )
    sol = rem.solicitud
    # #55: con novedades es otro aviso, para que la campana lo diga sin pedir nada más (solo viaja tipo e id, D22)
    tipo = "remision.recibida_novedades" if novedades else "remision.recibida"
    publicar(tipo, sol.pk, usuarios=[sol.solicitante_id], perfiles=[ALMACEN, LIDER])
    publicar("remision.cambio", rem.pk, perfiles=[ALMACEN, OPERATIVO])
    sol_servicios.avisar_cambio(sol)
    return rec


def firmo_la_version(rec, version):
    """RN8 (D7, #157): una recepción solo vale para la versión que se firmó. Una versión posterior (almacén la
    modificó, o se firmó sin señal sobre una vieja) no está firmada: sus documentos no muestran esa firma."""
    return rec is not None and version is not None and rec.version_id == version.pk


def aviso_otra_version(rec, version):
    """Texto para la pantalla, el PDF y el Excel cuando la versión que se muestra no es la firmada (RN8)."""
    cuando = timezone.localtime(rec.firmada_en_dispositivo or rec.recibida_en).strftime("%d/%m/%Y %H:%M")
    return (
        f"Esta versión ({version.numero}) no tiene firma de recepción. La recepción que firmó {rec.firmante} "
        f"el {cuando} corresponde a la versión {rec.version.numero}. Su soporte de recepción tiene la firma."
    )


def resumen(rec, version=None):
    """Lo que se muestra de una recepción en el detalle de la remisión. `version` es la que se muestra (la vigente
    si no se dice): si no es la firmada, `firmo_esta_version` es falso y `aviso` lo explica (RN8)."""
    version = version or rec.remision.vigente
    firmo = firmo_la_version(rec, version)
    return {
        "firmo_esta_version": firmo,
        "aviso": "" if firmo else aviso_otra_version(rec, version),
        "id": str(rec.pk),
        "receptor": rec.receptor_id,
        "receptor_nombre": rec.receptor_nombre or _nombre(rec.receptor),
        "recibida_en": rec.recibida_en,
        "firmada_en_dispositivo": rec.firmada_en_dispositivo,
        "version": rec.version.numero,
        "version_desactualizada": rec.version_desactualizada,
        "con_novedades": rec.con_novedades,
        "elementos": [
            {
                "elemento": x.elemento_id,
                "material": x.elemento.material_id,
                "resultado": x.resultado,
                "recibido": str(x.recibido),
                "novedad": x.novedad,
            }
            for x in rec.elementos.select_related("elemento")
        ],
    }


def puede_ver_soporte(usuario, rec):
    """Matriz (03-permisos, «PDF de remisión y de recepción»): todos salvo Operativo lo ven; el Operativo, solo si la
    remisión es de una solicitud suya o si la recibió él."""
    if puede(usuario, "remision.ver_todas"):
        return True
    return bool(usuario and usuario.is_authenticated) and usuario.pk in (
        rec.receptor_id,
        rec.remision.solicitud.solicitante_id,
    )


def soporte(usuario, rec_id, request=None):
    """El soporte de recepción guardado (#51). Una recepción anterior al #51 lo arma ahora, una sola vez, con la
    leyenda «después de la firma», y queda en la bitácora. El Excel lo usa también: cita la huella de ese PDF."""
    rec = (
        Recepcion.objects.select_related("remision__solicitud", "version", "receptor")
        .defer("pdf_oficial")
        .filter(pk=rec_id)
        .first()
    )
    if rec is None:
        raise NotFound("Esa recepción no existe.")
    if not puede_ver_soporte(usuario, rec):
        raise PermissionDenied("Solo ves el soporte de las remisiones de tus solicitudes o de las que recibiste.")
    with transaction.atomic():
        rec = (
            Recepcion.objects.select_for_update(of=("self",))
            .select_related("remision", "version", "receptor")
            .get(pk=rec.pk)
        )
        if documentos.guardar(rec, despues_de_la_firma=True):
            registrar(
                Registro.Accion.GENERAR,
                usuario=usuario,
                objeto=rec,
                objeto_texto=f"Soporte de recepción de la remisión {rec.remision.numero_texto}",
                cambios={"soporte_sha256": rec.pdf_sha256, "despues_de_la_firma": True},
                request=request,
            )
    return rec


def soporte_excel(usuario, rec_id, request=None):
    """Excel del soporte (#51): se arma al pedirlo (D25), con el mismo permiso y desde la misma foto que el PDF."""
    rec = soporte(usuario, rec_id, request)
    return rec, documentos.generar_excel(rec)


CERO = Decimal("0")
