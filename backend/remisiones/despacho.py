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

from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import APIException, NotFound, PermissionDenied, ValidationError

from auditoria import consulta
from auditoria.models import Registro
from auditoria.servicios import registrar
from catalogo.nombres import ENTERO, nombrar_materiales
from configuracion.consecutivos import siguiente_remision
from configuracion.models import Empresa
from configuracion.servicios import Conflicto
from cuentas.permisos import ALMACEN, LIDER, OPERATIVO, puede
from notificaciones.eventos import publicar
from solicitudes import servicios as sol_servicios
from solicitudes.models import Solicitud

from . import documentos
from .models import ElementoRemision, Remision, VersionRemision

R = Remision.Estado
S = Solicitud.Estado
PREPARABLES = {S.AUTORIZADA, S.EN_PROCESO_DESPACHO}
ENVIADAS = {R.GENERADA, R.DESPACHADA, R.PENDIENTE_ENTREGA, R.RECIBIDA, R.RECIBIDA_NOVEDADES}
# #44 (D7): se modifica desde Generada en adelante (también recibida, cuando exista la recepción del #48)
MODIFICABLES = ENVIADAS
ANULABLES = {R.GENERADA, R.DESPACHADA, R.PENDIENTE_ENTREGA}
DESPACHABLES = {R.GENERADA, R.PENDIENTE_ENTREGA}  # desde Pendiente de entrega: volver a despachar (Q4, propuesta)
MAX_ELEMENTOS = 300
CERO = Decimal("0.00")


class EstadoRemision(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "estado"

    def __init__(self, rem, accion):
        super().__init__(
            {"detail": f"No se puede {accion}: la remisión está «{rem.get_estado_display()}».", "codigo": "estado"}
        )


class RemisionManualApagada(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "remision_manual"

    def __init__(self):
        super().__init__(
            {
                "detail": (
                    "Esta solicitud ya tiene una remisión y la configuración no permite otra (remisión manual, D14)."
                ),
                "codigo": "remision_manual",
            }
        )


def visibles(usuario):
    """Qué remisiones ve cada perfil (03-permisos). El operativo, las de sus solicitudes y las que recibió, ya
    generadas: una preparación es trabajo de almacén a medio hacer (AUD-106)."""
    if puede(usuario, "remision.ver_todas"):
        return Remision.objects.all()
    if puede(usuario, "remision.ver_propias"):
        return Remision.objects.filter(Q(solicitud__solicitante=usuario) | Q(recepcion__receptor=usuario)).exclude(
            estado=R.EN_PREPARACION
        )
    raise PermissionDenied("Tu perfil no ve los despachos.")


def _exigir(usuario):
    if not puede(usuario, "remision.preparar"):
        raise PermissionDenied("Solo almacén prepara el despacho.")


def _version(rem, version):
    if version is None:
        raise ValidationError({"version": ["Falta la versión de la preparación que estabas viendo."]})
    if int(version) != rem.version:
        raise Conflicto()


def _bloquear(rem):
    # AUD-43: si otra persona la descartó mientras esta petición esperaba el bloqueo, es un 404 claro (no un 500)
    bloqueada = Remision.objects.select_for_update().filter(pk=rem.pk).first()
    if bloqueada is None:
        raise NotFound("Esta preparación ya no existe: otra persona de almacén la descartó.")
    return bloqueada


def _texto(material, cantidad, observacion=""):
    obs = f" ({observacion})" if observacion else ""
    return f"{material.codigo} × {Decimal(cantidad).normalize():f}{obs}"


def _foto(version):
    return [_texto(e.material, e.cantidad, e.observacion) for e in version.elementos.select_related("material")]


def _avisar(rem):
    # Refresco para almacén (bandeja y pantallas de preparación abiertas); no se guarda como notificación
    publicar("remision.cambio", rem.pk, perfiles=[ALMACEN])


def _tocar_solicitud(sol):
    """AUD-38: preparar, descartar y generar cambian lo que se ve del despacho de la solicitud (sus remisiones, el
    saldo y si se puede cerrar). Se sube su versión y se avisa a quienes la ven: el detalle abierto en otro
    dispositivo se actualiza solo y un cierre confirmado sobre un saldo viejo choca (409)."""
    sol.version += 1
    sol.save(update_fields=["version", "actualizada_en"])
    sol_servicios.avisar_cambio(sol)


def contenido_remision(rem, version, sol):
    """AUD-36: foto comercial de una versión generada. Lo que dice la remisión al emitirse: número, solicitud,
    proyecto y cliente heredados (D21), y cada elemento con el código, el nombre y la unidad del catálogo de ese
    momento, lo enviado (columna E) y lo que seguía faltando (columna P). También si la unidad admitía decimales: con
    eso se valida la recepción de esta versión aunque después cambie el catálogo (AUD-50). No incluye el despacho
    (conductor) ni la recepción: son hechos posteriores que se guardan aparte."""
    pedido = {mid: p for mid, (_, p, _) in pendientes(sol).items()}
    return {
        "numero": rem.numero,
        "numero_texto": rem.numero_texto,
        "version": version.numero,
        # #44/#45: una versión nueva lleva su motivo y su fecha; la 1 no tiene motivo
        "motivo": version.motivo,
        "version_creada_en": version.creada_en.isoformat() if version.creada_en else None,
        "version_creada_por": version.creada_por.get_full_name() or version.creada_por.username,
        "solicitud": {"id": str(sol.pk), "numero": sol.numero},
        "solicitante": sol.solicitante.get_full_name() or sol.solicitante.username,
        "proyecto": {
            "id": rem.proyecto_id,
            "codigo": getattr(rem.proyecto, "codigo", ""),
            "nombre": rem.proyecto.nombre,
        },
        "cliente": {"id": rem.cliente_id, "nombre": rem.cliente.nombre} if rem.cliente_id else None,
        "es_ultima": rem.es_ultima,
        "generada_en": rem.generada_en.isoformat() if rem.generada_en else None,
        "generada_por": rem.generada_por.get_full_name() or rem.generada_por.username,
        "elementos": [
            {
                "material": e.material_id,
                "pedido": str(pedido.get(e.material_id, CERO)),  # columna Cant del formato (#45)
                "codigo": e.material.codigo,
                "nombre": e.material.nombre,
                "unidad": e.material.unidad,
                "unidad_nombre": e.material.unidad_nombre,
                "admite_decimales": e.material.admite_decimales,
                "cantidad": str(e.cantidad),
                "pendiente": None if e.pendiente is None else str(e.pendiente),
                "observacion": e.observacion,
            }
            for e in version.elementos.select_related("material").order_by("orden", "id")
        ],
    }


def pendientes(sol):
    """Lo que falta por enviar de cada material: lo pedido menos lo enviado en remisiones ya generadas (no anuladas).
    Devuelve {material_id: (material, pedido, pendiente)} en el orden de la solicitud."""
    enviado = dict(
        ElementoRemision.objects.filter(
            version__remision__solicitud=sol,
            version__remision__estado__in=ENVIADAS,
            version__vigente=True,  # AUD-41: cada remisión cuenta una sola vez, con su versión vigente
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
        resultado[mid] = (m, pedido, max(pedido - enviado.get(mid, CERO), CERO))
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
    # D14: otra remisión otro día sobre la misma solicitud, si la configuración lo permite
    if not Empresa.actual().remision_manual and sol.remisiones.filter(estado__in=ENVIADAS).exists():
        raise RemisionManualApagada()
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
    _tocar_solicitud(sol)
    return rem, True


def _validar(elementos, antes):
    """Cantidad > 0 (entera si la unidad no admite decimales), sin repetidos; un material archivado solo si ya
    estaba en la copia de trabajo."""
    if len(elementos) > MAX_ELEMENTOS:
        raise ValidationError({"elementos": [f"Máximo {MAX_ELEMENTOS} elementos por remisión."]})
    errores, vistos = {}, set()
    nombres = nombrar_materiales(el["material"] for el in elementos)
    for i, el in enumerate(elementos):
        m, cant = el["material"], el["cantidad"]
        if m.pk in vistos:
            errores[i] = f"{nombres[m.pk]} está repetido: deja una sola fila."
        elif cant <= 0:
            errores[i] = "La cantidad debe ser mayor que cero."
        elif not m.admite_decimales and cant != cant.to_integral_value():
            errores[i] = f"{nombres[m.pk]}: {ENTERO}."
        elif not m.activo and m.pk not in antes:
            errores[i] = f"{nombres[m.pk]} está archivado en el catálogo: quítalo de la lista."
        vistos.add(m.pk)
    if errores:
        raise ValidationError({"elementos": {str(k): [v] for k, v in errores.items()}})


def _revalidar(elementos):
    """AUD-42: al generar se vuelve a mirar el catálogo. Si un material dejó de admitir decimales después de
    prepararlo, no se emite una cantidad que la unidad ya no acepta: hay que revisar la preparación. Un material
    archivado que ya estaba en la copia de trabajo sigue valiendo (misma regla que al editar)."""
    nombres = nombrar_materiales(e.material for e in elementos)
    errores = {
        str(i): [f"{nombres[e.material_id]}: ya no admite decimales. Revisa la cantidad y {ENTERO}."]
        for i, e in enumerate(elementos)
        if not e.material.admite_decimales and e.cantidad != e.cantidad.to_integral_value()
    }
    if errores:
        raise ValidationError({"elementos": errores})


@transaction.atomic
def editar(usuario, rem, elementos, version=None, request=None):
    """Reemplaza lo que va en la preparación (D5: sin justificar cada cambio)."""
    _exigir(usuario)
    rem = _bloquear(rem)
    _version(rem, version)
    if rem.estado != R.EN_PREPARACION:
        raise EstadoRemision(rem, "editar")
    v = rem.vigente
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
        cambios={"elementos": [_foto(rem.vigente), None]},
        detalle="Preparación descartada",
        request=request,
    )
    rem.delete()
    if not sol.remisiones.exists():
        sol = sol_servicios.volver_a_autorizada(sol, usuario, detalle="Se descartó la preparación del despacho")
    else:
        _tocar_solicitud(sol)
    publicar("remision.cambio", pk, perfiles=[ALMACEN])
    return sol


@transaction.atomic
def generar(usuario, rem, es_ultima=False, version=None, request=None):
    """En preparación → Generada (#41): número de la serie de remisiones (D9, sin duplicados: la serie bloquea su
    fila), foto de lo que falta por enviar (columna P) y, si es la última, la solicitud pasa a Remisionada (D5).

    Hereda de la solicitud el proyecto y el cliente (D21): no se eligen ni se escriben en la remisión.
    """
    _exigir(usuario)
    sol = sol_servicios._bloquear(rem.solicitud)  # mismo orden que preparar y descartar
    rem = _bloquear(rem)
    _version(rem, version)
    if rem.estado != R.EN_PREPARACION:
        raise EstadoRemision(rem, "generar")
    if sol.estado != S.EN_PROCESO_DESPACHO:
        raise sol_servicios.EstadoInvalido(sol, "generar la remisión")
    # D14 (AUD-42): la configuración pudo cambiar después de abrir la preparación
    if not Empresa.actual().remision_manual and sol.remisiones.filter(estado__in=ENVIADAS).exists():
        raise RemisionManualApagada()
    v = rem.vigente
    elementos = list(v.elementos.select_related("material"))
    if not elementos:
        raise ValidationError({"elementos": ["Agrega al menos un elemento antes de generar la remisión."]})
    _revalidar(elementos)
    rem.numero = siguiente_remision()
    rem.estado = R.GENERADA
    rem.es_ultima = bool(es_ultima)
    rem.proyecto_id, rem.cliente_id = sol.proyecto_id, sol.cliente_id  # lo vigente de la solicitud al generar
    rem.generada_en = timezone.now()
    rem.generada_por = usuario
    rem.version += 1
    rem.save()
    # Columna P: lo que sigue faltando de cada elemento después de esta remisión (foto: no cambia después)
    faltan = {mid: pendiente for mid, (_, _, pendiente) in pendientes(sol).items()}
    for e in elementos:
        e.pendiente = faltan.get(e.material_id, CERO)
    ElementoRemision.objects.bulk_update(elementos, ["pendiente"])
    # AUD-36: foto comercial inmutable de lo emitido; de aquí salen los documentos (#45)
    v.contenido = contenido_remision(rem, v, sol)
    v.contenido_sha256 = sol_servicios.huella(v.contenido)
    v.save(update_fields=["contenido", "contenido_sha256"])
    documentos.guardar_oficial(rem, v, request)  # #45, D25
    cambios = {
        "numero": rem.numero_texto,
        "solicitud": sol.numero,
        "es_ultima": rem.es_ultima,
        "elementos": _foto(v),
        "contenido_sha256": v.contenido_sha256,
    }
    if rem.es_ultima:
        # AUD-37: marcarla última con saldo cierra la solicitud igual que «Cerrar despacho»; lo que quedó sin
        # enviar también queda escrito en la bitácora (sin exigir motivo: D5 no lo pide; pregunta abierta a ILUX)
        faltante = [f for f in saldo(sol) if f["pendiente"] > 0]
        cambios["quedo_pendiente"] = [_texto_saldo(f) for f in faltante] or None
    registrar(
        Registro.Accion.GENERAR,
        usuario=usuario,
        objeto=rem,
        objeto_texto=f"Remisión {rem.numero_texto}",
        cambios=cambios,
        request=request,
    )
    if rem.es_ultima:
        sol_servicios.marcar_remisionada(sol, usuario)
    else:
        _tocar_solicitud(sol)
    # Aviso al solicitante (queda en su campana y lleva a su solicitud) y refresco de almacén
    publicar("remision.generada", sol.pk, usuarios=[sol.solicitante_id])
    _avisar(rem)
    return rem


def saldo(sol):
    """Saldo de la solicitud entre todas sus remisiones generadas (#42, columna P): por material, lo pedido, lo
    enviado y lo que falta. Lo que almacén agregó y no estaba en la solicitud sale con pedido 0 (P3)."""
    enviado = OrderedDict(
        (mid, (m_codigo, total))
        for mid, m_codigo, total in ElementoRemision.objects.filter(
            version__remision__solicitud=sol, version__remision__estado__in=ENVIADAS, version__vigente=True
        )
        .values_list("material_id", "material__codigo")
        .annotate(total=Sum("cantidad"))
        .order_by("material__codigo")
    )
    filas = []
    for mid, (m, pedido, pendiente) in pendientes(sol).items():
        filas.append(_fila(m, pedido, enviado.pop(mid, (None, CERO))[1], pendiente))
    if enviado:
        from catalogo.models import Material

        for m in Material.objects.filter(pk__in=enviado.keys()).order_by("codigo"):
            filas.append(_fila(m, CERO, enviado[m.pk][1], CERO))
    return filas


def _fila(m, pedido, enviado, pendiente):
    return {
        "material": m.pk,
        "codigo": m.codigo,
        "nombre": m.nombre,
        "unidad": m.unidad,
        "pedido": pedido,
        "enviado": enviado,
        "pendiente": pendiente,
    }


def puede_cerrar(usuario, sol):
    """Cerrar el despacho sin otra remisión: con al menos una generada y ninguna preparación abierta (#42)."""
    return (
        puede(usuario, "remision.preparar")
        and sol.estado == S.EN_PROCESO_DESPACHO
        and sol.remisiones.filter(estado__in=ENVIADAS).exists()
        and not sol.remisiones.filter(estado=R.EN_PREPARACION).exists()
    )


@transaction.atomic
def cerrar(usuario, sol, motivo="", version=None, request=None):
    """En proceso de despacho → Remisionada completamente sin generar otra remisión (#42): cuando a la última no se
    le marcó «última», o cuando el cliente ya no necesita lo que falta. Con algo pendiente, el motivo es
    obligatorio y queda en la bitácora con el saldo."""
    _exigir(usuario)
    sol = sol_servicios._bloquear(sol)
    sol_servicios._version(sol, version)
    if sol.estado != S.EN_PROCESO_DESPACHO:
        raise sol_servicios.EstadoInvalido(sol, "cerrar el despacho")
    if not sol.remisiones.filter(estado__in=ENVIADAS).exists():
        raise ValidationError({"detail": "La solicitud todavía no tiene ninguna remisión generada."})
    if sol.remisiones.filter(estado=R.EN_PREPARACION).exists():
        raise ValidationError({"detail": "Hay una preparación abierta: genérala o descártala antes de cerrar."})
    faltante = [f for f in saldo(sol) if f["pendiente"] > 0]
    motivo = (motivo or "").strip()
    if faltante and not motivo:
        raise ValidationError({"motivo": ["Todavía falta enviar algo: escribe por qué se cierra el despacho."]})
    registrar(
        Registro.Accion.MODIFICAR,
        usuario=usuario,
        objeto=sol,
        cambios={"quedo_pendiente": [_texto_saldo(f) for f in faltante] or None},
        detalle=f"Cerró el despacho{': ' + motivo if motivo else ''}",
        request=request,
    )
    sol_servicios.marcar_remisionada(sol, usuario, detalle="Despacho cerrado sin otra remisión")
    sol.refresh_from_db()
    return sol


def _texto_saldo(f):
    return f"{f['codigo']} × {f['pendiente'].normalize():f}"


def limpiar_nombre(texto):
    """ "  juan   pérez " → "juan pérez": sin espacios de sobra (el texto es libre, D15)."""
    return " ".join((texto or "").split())


@transaction.atomic
def despachar(usuario, rem, conductor, version=None, request=None):
    """Generada → Despachada (#43): almacén indica quién la lleva (solo el nombre, D15/P5). No se asigna a nadie:
    la recibe quien escanee el QR en la obra (D16, #48)."""
    _exigir(usuario)
    rem = _bloquear(rem)
    _version(rem, version)
    if rem.estado not in DESPACHABLES:
        raise EstadoRemision(rem, "despachar")
    estado_antes = rem.get_estado_display()
    conductor_antes = rem.conductor or None
    conductor = limpiar_nombre(conductor)
    if not conductor:
        raise ValidationError({"conductor": ["Escribe el nombre de quien lleva la remisión."]})
    rem.conductor = conductor[:150]
    rem.estado = R.DESPACHADA
    rem.despachada_en = timezone.now()
    rem.despachada_por = usuario
    rem.version += 1
    rem.save()
    registrar(
        Registro.Accion.DESPACHAR,
        usuario=usuario,
        objeto=rem,
        objeto_texto=f"Remisión {rem.numero_texto}",
        cambios={"estado": [estado_antes, "Despachada"], "conductor": [conductor_antes, rem.conductor]},
        request=request,
    )
    # Al solicitante, en su campana (lleva a su solicitud); refresco para almacén y para los operativos, que son
    # quienes pueden recibirla (D16)
    publicar("remision.despachada", rem.solicitud_id, usuarios=[rem.solicitud.solicitante_id])
    publicar("remision.cambio", rem.pk, perfiles=[ALMACEN, OPERATIVO])
    # Quien tenga abierto el detalle de la solicitud ve el cambio (AUD-38). No cambia el saldo: no sube su versión
    sol_servicios.avisar_cambio(rem.solicitud)
    return rem


def conductores(q="", limite=10):
    """Nombres ya usados, para sugerir mientras se escribe (D15). Sin tabla aparte: salen de las remisiones."""
    qs = Remision.objects.exclude(conductor="").order_by("-despachada_en")
    if q:
        qs = qs.filter(conductor__icontains=q.strip())
    vistos, nombres = set(), []
    for n in qs.values_list("conductor", flat=True)[:500]:
        clave = n.casefold()
        if clave not in vistos:
            vistos.add(clave)
            nombres.append(n)
        if len(nombres) >= limite:
            break
    return nombres


# ---------------------------------------------------------------------------------------------------------------
# #44 (D7, D29): modificar con versión nueva, anular y marcar "pendiente de entrega". Todo con motivo y con señal
# ---------------------------------------------------------------------------------------------------------------


def _motivo(motivo):
    motivo = " ".join((motivo or "").split())
    if not motivo:
        raise ValidationError({"motivo": ["Escribe el motivo: queda en la bitácora y en la remisión."]})
    return motivo[:1000]


def _receptor(rem):
    """Quien recibió (cuando exista la recepción del #48): también se le avisa de una modificación."""
    rec = getattr(rem, "recepcion", None)
    return getattr(rec, "receptor_id", None)


@transaction.atomic
def modificar(usuario, rem, elementos, motivo, version=None, request=None):
    """Versión nueva de una remisión ya generada (D7). La anterior queda intacta con su foto, su columna P y, cuando
    exista, su firma de recepción: ya no cuenta para el saldo. El número de la remisión no cambia.

    Pendiente con ILUX: si con el cambio vuelve a faltar algo en una solicitud Remisionada, la solicitud NO se reabre
    (propuesta de la matriz del #44); el saldo lo muestra."""
    _exigir(usuario)
    sol = sol_servicios._bloquear(rem.solicitud)
    rem = _bloquear(rem)
    _version(rem, version)
    if rem.estado not in MODIFICABLES:
        raise EstadoRemision(rem, "modificar")
    motivo = _motivo(motivo)
    if not elementos:
        raise ValidationError(
            {"elementos": ["Una versión no puede quedar vacía: si ya no va nada, anula la remisión."]}
        )
    anterior = rem.vigente
    _validar(elementos, {e.material_id for e in anterior.elementos.all()})
    antes = _foto(anterior)
    nuevos = [(el["material"], el["cantidad"], el.get("observacion", "")) for el in elementos]
    if [_texto(m, c, o) for m, c, o in nuevos] == antes:
        raise ValidationError({"elementos": ["No cambiaste nada: la versión nueva sería igual a la vigente."]})
    anterior.vigente = False
    anterior.save(update_fields=["vigente"])
    nueva = VersionRemision.objects.create(
        remision=rem, numero=anterior.numero + 1, motivo=motivo, creada_por=usuario, vigente=True
    )
    filas = ElementoRemision.objects.bulk_create(
        [
            ElementoRemision(version=nueva, material=m, cantidad=c, observacion=o, orden=i)
            for i, (m, c, o) in enumerate(nuevos)
        ]
    )
    # Columna P de la versión nueva: lo que falta con esta versión en lugar de la anterior
    faltan = {mid: pendiente for mid, (_, _, pendiente) in pendientes(sol).items()}
    for e in filas:
        e.pendiente = faltan.get(e.material_id, CERO)
    ElementoRemision.objects.bulk_update(filas, ["pendiente"])
    nueva.refresh_from_db()
    nueva.contenido = contenido_remision(rem, nueva, sol)
    nueva.contenido_sha256 = sol_servicios.huella(nueva.contenido)
    nueva.save(update_fields=["contenido", "contenido_sha256"])
    documentos.guardar_oficial(rem, nueva, request)  # #45, D25
    rem.version += 1
    rem.save(update_fields=["version", "actualizada_en"])
    registrar(
        Registro.Accion.MODIFICAR,
        usuario=usuario,
        objeto=rem,
        objeto_texto=f"Remisión {rem.numero_texto}",
        cambios={
            "version": [anterior.numero, nueva.numero],
            "elementos": [antes, _foto(nueva)],
            "contenido_sha256": nueva.contenido_sha256,
        },
        detalle=motivo,
        request=request,
    )
    destinatarios = [u for u in {sol.solicitante_id, _receptor(rem)} if u]
    publicar("remision.modificada", sol.pk, usuarios=destinatarios)
    _avisar_cambio_remision(rem)
    _tocar_solicitud(sol)
    return rem


@transaction.atomic
def anular(usuario, rem, motivo, version=None, request=None):
    """Generada, Despachada o Pendiente de entrega → Anulada (D7). Deja de sumar al saldo; el número no se reutiliza
    y todas sus versiones se conservan.

    Pendiente con ILUX: si era la última de una solicitud Remisionada, la solicitud sigue Remisionada (no se reabre
    sola); la pantalla lo advierte antes de confirmar."""
    if not puede(usuario, "remision.anular"):
        raise PermissionDenied("Tu perfil no anula remisiones.")
    sol = sol_servicios._bloquear(rem.solicitud)
    rem = _bloquear(rem)
    _version(rem, version)
    if rem.estado not in ANULABLES:
        raise EstadoRemision(rem, "anular")
    motivo = _motivo(motivo)
    estado_antes = rem.get_estado_display()
    rem.estado = R.ANULADA
    rem.anulada_en = timezone.now()
    rem.anulada_por = usuario
    rem.motivo_anulacion = motivo
    rem.version += 1
    rem.save()
    registrar(
        Registro.Accion.ANULAR,
        usuario=usuario,
        objeto=rem,
        objeto_texto=f"Remisión {rem.numero_texto}",
        cambios={"estado": [estado_antes, "Anulada"], "numero": rem.numero_texto, "es_ultima": rem.es_ultima},
        detalle=motivo,
        request=request,
    )
    publicar("remision.anulada", sol.pk, usuarios=[sol.solicitante_id], perfiles=[ALMACEN])
    _avisar_cambio_remision(rem)
    _tocar_solicitud(sol)
    return rem


@transaction.atomic
def no_entregada(usuario, rem, motivo, version=None, request=None):
    """Despachada → Pendiente de entrega (D29): siniestro, no entrega u otra causa. Sigue sumando al saldo (el
    material salió de bodega, propuesta). Desde ahí se vuelve a despachar (Q4), se modifica, se anula o se recibe
    (#48)."""
    if not puede(usuario, "remision.pendiente_entrega"):
        raise PermissionDenied("Tu perfil no marca remisiones como no entregadas.")
    rem = _bloquear(rem)
    _version(rem, version)
    if rem.estado != R.DESPACHADA:
        raise EstadoRemision(rem, "marcar como no entregada")
    motivo = _motivo(motivo)
    rem.estado = R.PENDIENTE_ENTREGA
    rem.no_entregada_en = timezone.now()
    rem.no_entregada_por = usuario
    rem.motivo_no_entrega = motivo
    rem.version += 1
    rem.save()
    registrar(
        Registro.Accion.CAMBIAR_ESTADO,
        usuario=usuario,
        objeto=rem,
        objeto_texto=f"Remisión {rem.numero_texto}",
        cambios={"estado": ["Despachada", "Pendiente de entrega"], "conductor": rem.conductor},
        detalle=motivo,
        request=request,
    )
    publicar(
        "remision.pendiente_entrega",
        rem.solicitud_id,
        usuarios=[rem.solicitud.solicitante_id],
        perfiles=[ALMACEN, LIDER],
    )
    _avisar_cambio_remision(rem)
    sol_servicios.avisar_cambio(rem.solicitud)
    return rem


def _avisar_cambio_remision(rem):
    publicar("remision.cambio", rem.pk, perfiles=[ALMACEN, OPERATIVO])


def historial(usuario, rem):
    """#165 (§12): la línea de tiempo de la remisión, desde la preparación: sus registros y los de su recepción (el
    soporte armado después de la firma se registra sobre la recepción). Solo para quien ve la bitácora."""
    try:
        rec = rem.recepcion
    except ObjectDoesNotExist:
        rec = None
    return consulta.historial(usuario, rem, rec)
