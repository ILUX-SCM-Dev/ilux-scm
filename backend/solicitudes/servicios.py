"""Reglas y estados de la solicitud (#27). Único lugar donde cambia `estado` (D23, docs/diseno/02-estados.md).

Cada transición: bloquea la fila, revisa el perfil, el estado y la `version`, guarda, escribe en la bitácora y publica
su aviso después del commit (D22). Las vistas solo traducen HTTP.
"""

import hashlib
import json
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError

from auditoria.models import ImagenFirma, Registro
from auditoria.servicios import diferencias, registrar
from catalogo.nombres import ENTERO, nombrar_materiales
from configuracion.consecutivos import formato_solicitud, siguiente_solicitud
from configuracion.models import Empresa
from configuracion.servicios import Conflicto
from cuentas.nombres import nombre_de
from cuentas.permisos import ADMIN, ALMACEN, DIRECTOR, LIDER, perfil_de, puede
from notificaciones.eventos import publicar

from .models import ActividadSolicitud, AprobacionCliente, Autorizacion, Devolucion, ElementoSolicitud, Solicitud

E = Solicitud.Estado
PARA_ALMACEN = {E.AUTORIZADA, E.EN_PROCESO_DESPACHO, E.REMISIONADA}

EDITABLES_SOLICITANTE = {E.EN_ELABORACION, E.DEVUELTA}
CANCELABLES = {
    E.EN_ELABORACION,
    E.EN_REVISION,
    E.DEVUELTA,
    E.PENDIENTE_APROBACION_CLIENTE,
    E.PENDIENTE_AUTORIZACION,
    E.AUTORIZADA,
}
# Lo que la líder puede cambiar en la revisión (§6.6); el proyecto y el tipo de solicitud son del solicitante
CAMPOS_LIDER = {
    "elementos",
    "actividades",
    "observaciones",
    "fecha_requerida",
    "tecnicos",
    "auxiliares",
    "horas",
    "dias",
    "horario",
    "vehiculo_empresa",
    "viaticos",
}
CAMPOS = [
    "proyecto",
    "fecha_requerida",
    "numero_servicio",
    "numero_cotizacion_interna",
    "tipo_material",
    "tipo_herramientas",
    "tipo_equipo_seguridad",
    "tipo_cotizacion",
    "observaciones",
    "tecnicos",
    "auxiliares",
    "horas",
    "dias",
    "horario",
    "vehiculo_empresa",
    "viaticos",
]


class EstadoInvalido(APIException):
    """La solicitud ya no está en el estado que permite la acción (otra persona se adelantó o la pantalla es vieja)."""

    status_code = status.HTTP_409_CONFLICT
    default_code = "estado"

    def __init__(self, sol, accion):
        super().__init__(
            {"detail": f"No se puede {accion}: la solicitud está «{sol.get_estado_display()}».", "codigo": "estado"}
        )


# ---------------------------------------------------------------- utilidades


def _bloquear(sol):
    return Solicitud.objects.select_for_update().get(pk=sol.pk)


def _version(sol, version):
    """AUD-07: toda edición y toda acción traen la versión que tenía la pantalla (la API ya exige que venga)."""
    if version is None:
        raise ValidationError({"version": ["Falta la versión de la solicitud que estabas viendo."]})
    if int(version) != sol.version:
        raise Conflicto()


def _es_solicitante(usuario, sol):
    return sol.solicitante_id == usuario.pk


def _texto_elemento(e):
    obs = f" ({e.observacion})" if e.observacion else ""
    return f"{e.material.codigo} × {e.cantidad.normalize():f}{obs}"


def foto(sol):
    """Estado comparable para la bitácora: campos + elementos y actividades como texto."""
    d = {c: getattr(sol, c) for c in CAMPOS}
    d["proyecto"] = str(sol.proyecto) if sol.proyecto_id else None
    d["elementos"] = [_texto_elemento(e) for e in sol.elementos.select_related("material")]
    d["actividades"] = list(sol.actividades.values_list("descripcion", flat=True))
    return d


def _original(sol):
    return {
        "elementos": [
            {
                "material": e.material_id,
                "codigo": e.material.codigo,
                "nombre": e.material.nombre,
                "unidad": e.material.unidad,
                "cantidad": str(e.cantidad),
                "observacion": e.observacion,
            }
            for e in sol.elementos.select_related("material")
        ],
        "actividades": list(sol.actividades.values_list("descripcion", flat=True)),
    }


def contenido_comercial(sol):
    """AUD-16: foto completa de lo que se autoriza, con los nombres tal como están ahora (se guarda al firmar)."""
    return {
        "numero": sol.numero,
        "proyecto": {
            "id": sol.proyecto_id,
            "codigo": getattr(sol.proyecto, "codigo", ""),
            "nombre": sol.proyecto.nombre,
        }
        if sol.proyecto_id
        else None,
        "cliente": {"id": sol.cliente_id, "nombre": sol.cliente.nombre} if sol.cliente_id else None,
        "solicitante": (sol.solicitante.get_full_name() or sol.solicitante.username),
        "fecha_requerida": sol.fecha_requerida.isoformat() if sol.fecha_requerida else None,
        "numero_servicio": sol.numero_servicio,
        "numero_cotizacion_interna": sol.numero_cotizacion_interna,
        "tipos": {
            c: getattr(sol, c)
            for c in ("tipo_material", "tipo_herramientas", "tipo_equipo_seguridad", "tipo_cotizacion")
        },
        "elementos": [
            {
                "material": e.material_id,
                "codigo": e.material.codigo,
                "nombre": e.material.nombre,
                "unidad": e.material.unidad,
                "unidad_nombre": e.material.unidad_nombre,
                "cantidad": str(e.cantidad),
                "observacion": e.observacion,
            }
            for e in sol.elementos.select_related("material").order_by("orden", "id")
        ],
        "actividades": list(sol.actividades.order_by("orden", "id").values_list("descripcion", flat=True)),
        "observaciones": sol.observaciones,
        "tecnicos": sol.tecnicos,
        "auxiliares": sol.auxiliares,
        "horas": str(sol.horas) if sol.horas is not None else None,
        "dias": sol.dias,
        "horario": sol.horario,
        "vehiculo_empresa": sol.vehiculo_empresa,
        "viaticos": sol.viaticos,
    }


def huella(contenido):
    return hashlib.sha256(json.dumps(contenido, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def requisitos(sol, al_enviar=False):
    """Lo mínimo para que la solicitud siga su camino (AUD-05). Un borrador puede estar incompleto; desde que se
    envía, toda transición la revalida: nada llega a autorización ni a almacén sin proyecto, fecha y elementos.

    Al enviar se exige además que el proyecto y los materiales estén activos (no se piden cosas archivadas); después
    no, porque archivar algo en el catálogo no invalida lo que ya se revisó."""
    errores = {}
    if not sol.proyecto_id:
        errores["proyecto"] = ["Elige el proyecto."]
    elif al_enviar and sol.proyecto.archivado:
        errores["proyecto"] = ["Ese proyecto está archivado: elige uno activo."]
    if not sol.fecha_requerida:
        errores["fecha_requerida"] = ["Indica para cuándo se necesita."]
    elementos = list(sol.elementos.select_related("material"))
    if not elementos:
        errores["elementos"] = ["La solicitud debe tener al menos un elemento. Para anularla, cancélala."]
    elif al_enviar:
        nombres = nombrar_materiales(e.material for e in elementos)
        archivados = [nombres[e.material_id] for e in elementos if not e.material.activo]
        if archivados:
            errores["elementos"] = [
                f"Quita de la lista lo que ya no está en el catálogo (archivado): {'; '.join(archivados)}."
            ]
    return errores


def _exigir_requisitos(sol, al_enviar=False):
    errores = requisitos(sol, al_enviar)
    if errores:
        raise ValidationError(errores)


def _exigir_solicitante(usuario, sol, accion):
    """Es suya y su perfil todavía crea solicitudes (si le cambiaron el perfil, ya no la toca)."""
    if not _es_solicitante(usuario, sol) or not puede(usuario, "solicitud.crear"):
        raise PermissionDenied(f"Solo quien hizo la solicitud, con perfil operativo, la puede {accion}.")


def _validar_elementos(elementos, antes=frozenset()):
    """Cantidad > 0, entera si la unidad no admite decimales; material activo salvo que ya estuviera en la solicitud."""
    errores = {}
    nombres = nombrar_materiales(el["material"] for el in elementos)
    for i, el in enumerate(elementos):
        m, cant = el["material"], el["cantidad"]
        if cant <= 0:
            errores[i] = "La cantidad debe ser mayor que cero."
        elif not m.admite_decimales and cant != cant.to_integral_value():
            errores[i] = f"{nombres[m.pk]}: {ENTERO}."
        elif not m.activo and m.pk not in antes:
            errores[i] = f"{nombres[m.pk]} está archivado en el catálogo: quítalo de la lista."
    if errores:
        raise ValidationError({"elementos": {str(k): [v] for k, v in errores.items()}})


def _aplicar(sol, datos):
    """Guarda los campos y reemplaza elementos y actividades si vienen."""
    for campo in CAMPOS:
        if campo in datos:
            setattr(sol, campo, datos[campo])
    if "proyecto" in datos and sol.proyecto_id and sol.proyecto.archivado:
        raise ValidationError({"proyecto": ["Ese proyecto está archivado: elige uno activo."]})
    sol.save()
    if "elementos" in datos:
        antes = set(sol.elementos.values_list("material_id", flat=True))
        _validar_elementos(datos["elementos"], antes)
        sol.elementos.all().delete()
        ElementoSolicitud.objects.bulk_create(
            ElementoSolicitud(
                solicitud=sol,
                material=el["material"],
                cantidad=Decimal(el["cantidad"]),
                observacion=el.get("observacion", ""),
                orden=i,
            )
            for i, el in enumerate(datos["elementos"])
        )
    if "actividades" in datos:
        sol.actividades.all().delete()
        ActividadSolicitud.objects.bulk_create(
            ActividadSolicitud(solicitud=sol, orden=i, descripcion=t)
            for i, t in enumerate(t.strip() for t in datos["actividades"])
            if t
        )


def avisar_cambio(sol, estaba=None):
    """Refresca las pantallas de quienes ven la solicitud (AUD-08). No es una notificación: esas son los eventos
    dirigidos de 02-estados (solicitud.enviada, .autorizada...). Destinatarios = las reglas de visibilidad de la API."""
    perfiles = [LIDER, DIRECTOR, ADMIN]
    if sol.estado in PARA_ALMACEN or estaba in PARA_ALMACEN:
        perfiles.append(ALMACEN)
    publicar("solicitud.cambio", sol.pk, usuarios=[sol.solicitante_id], perfiles=perfiles)


def _cambiar(sol, nuevo, usuario, request, detalle="", fecha_dispositivo=None):
    antes = sol.get_estado_display()
    estaba = sol.estado
    sol.estado = nuevo
    sol.version += 1
    sol.save()
    registrar(
        Registro.Accion.CAMBIAR_ESTADO,
        usuario=usuario,
        objeto=sol,
        cambios={"estado": [antes, sol.get_estado_display()]},
        detalle=detalle,
        request=request,
        fecha_dispositivo=fecha_dispositivo,
    )
    avisar_cambio(sol, estaba)


def _firma(sol, usuario, imagen):
    """Guarda la firma (PNG ya validado) de la líder o del director. Con una basta (D2)."""
    perfil = perfil_de(usuario)
    if not puede(usuario, "solicitud.firmar") or perfil not in (LIDER, DIRECTOR):
        raise PermissionDenied("Solo la líder de servicios o el director firman la autorización.")
    contenido = contenido_comercial(sol)
    a = Autorizacion(
        solicitud=sol,
        tipo=perfil,
        usuario=usuario,
        usuario_nombre=nombre_de(usuario),  # AUD-52: si después se edita el usuario, el documento no cambia
        imagen_firma=ImagenFirma.guardar(imagen),  # en la base, no en el disco (D25, #156)
        sha256=hashlib.sha256(imagen).hexdigest(),
        contenido=contenido,
        contenido_sha256=huella(contenido),
        version_firmada=sol.version,  # la que vio quien firma: _version() ya la comprobó (AUD-15)
    )
    a.save()
    registrar(
        Registro.Accion.FIRMAR,
        usuario=usuario,
        objeto=sol,
        # Permiten comprobar después que ni la imagen ni el contenido firmado cambiaron (AUD-16)
        cambios={"firma_sha256": a.sha256, "contenido_sha256": a.contenido_sha256, "version": a.version_firmada},
        detalle=f"Autorizó como {a.get_tipo_display()}",
    )
    return a


def _avisar_autorizada(sol):
    # #174: dos avisos con su propio texto: a Almacén le toca despacharla; a quien la pidió, saber que la autorizaron
    publicar("solicitud.autorizada", sol.pk, perfiles=[ALMACEN])
    publicar("solicitud.autorizada_solicitante", sol.pk, usuarios=[sol.solicitante_id])


def _avisar_pendiente(sol):
    publicar("solicitud.pendiente_autorizacion", sol.pk, perfiles=[DIRECTOR])


# ---------------------------------------------------------------- qué puede hacer cada quien


def acciones(usuario, sol):
    """Lo que esta persona puede hacer ahora con la solicitud (la pantalla muestra solo esos botones)."""
    perfil = perfil_de(usuario)
    propia = _es_solicitante(usuario, sol) and puede(usuario, "solicitud.crear")
    r = []
    if sol.estado in EDITABLES_SOLICITANTE and propia:
        r += ["editar", "enviar"]
    if sol.estado == E.EN_REVISION and perfil == LIDER:
        r += ["editar", "devolver", "aprobar_revision"]
    if sol.estado == E.PENDIENTE_APROBACION_CLIENTE and perfil == LIDER:
        r.append("aprobacion_cliente")
    if sol.estado == E.PENDIENTE_AUTORIZACION and perfil in (LIDER, DIRECTOR):
        r.append("firmar")
    if _puede_cancelar(usuario, sol):
        r.append("cancelar")
    return r


def _puede_cancelar(usuario, sol):
    if sol.estado not in CANCELABLES:
        return False
    if perfil_de(usuario) in (LIDER, ADMIN):
        # Hasta Autorizada; con la primera remisión pasa a En proceso de despacho y ya no se cancela (Q3)
        return True
    return _es_solicitante(usuario, sol) and sol.estado != E.AUTORIZADA and not sol.autorizaciones.exists()


# ---------------------------------------------------------------- crear y editar


@transaction.atomic
def crear(usuario, datos, request=None, fecha_dispositivo=None):
    """Borrador nuevo (también sin señal). Sin límite de tiempo en elaboración (D8)."""
    if not puede(usuario, "solicitud.crear"):
        raise PermissionDenied("Tu perfil no crea solicitudes.")
    if datos.get("id") and Solicitud.objects.filter(pk=datos["id"]).exists():
        raise ValidationError({"id": ["Ya existe una solicitud con ese identificador."]})
    sol = Solicitud(solicitante=usuario, **({"id": datos["id"]} if datos.get("id") else {}))
    _aplicar(sol, datos)
    registrar(
        Registro.Accion.CREAR,
        usuario=usuario,
        objeto=sol,
        cambios=foto(sol),
        request=request,
        fecha_dispositivo=fecha_dispositivo,
    )
    return sol


@transaction.atomic
def editar(usuario, sol, datos, version=None, request=None, fecha_dispositivo=None):
    """El solicitante edita su borrador o la devuelta; la líder modifica elementos en la revisión (§6.6)."""
    sol = _bloquear(sol)
    if sol.estado in EDITABLES_SOLICITANTE:
        _exigir_solicitante(usuario, sol, "editar")
    elif sol.estado == E.EN_REVISION:
        if not puede(usuario, "solicitud.revisar"):
            raise PermissionDenied("En revisión solo la líder de servicios modifica la solicitud.")
        otros = set(datos) - CAMPOS_LIDER
        if otros:
            raise ValidationError({c: ["En la revisión no se cambia este dato."] for c in sorted(otros)})
    else:
        raise EstadoInvalido(sol, "editar")
    _version(sol, version)
    antes = foto(sol)
    _aplicar(sol, datos)
    if sol.estado == E.EN_REVISION:
        _exigir_requisitos(sol)  # la líder no puede dejarla sin elementos, proyecto ni fecha (AUD-05)
    cambios = diferencias(antes, foto(sol))
    # Toda edición aceptada sube la versión una vez, cambie o no algo: así la cola sin conexión sabe cuál sigue
    sol.version += 1
    sol.save(update_fields=["version", "actualizada_en"])
    if cambios:
        registrar(
            Registro.Accion.MODIFICAR,
            usuario=usuario,
            objeto=sol,
            cambios=cambios,
            detalle="Modificó en la revisión" if sol.estado == E.EN_REVISION else "",
            request=request,
            fecha_dispositivo=fecha_dispositivo,
        )
    # AUD-15: una edición de la líder (o del solicitante en una devuelta) también cambia lo que ven las demás
    # pantallas abiertas: se refrescan y quien tenga un formulario o una firma a medias recibe el aviso. Un borrador
    # que nunca se envió solo lo ve su autor; no hace falta avisar a nadie.
    if sol.estado != E.EN_ELABORACION:
        avisar_cambio(sol)
    return sol


# ---------------------------------------------------------------- transiciones


@transaction.atomic
def enviar(usuario, sol, version=None, request=None, fecha_dispositivo=None):
    """En elaboración o Devuelta → En revisión. La primera vez recibe su número (D11): con señal, en el servidor."""
    sol = _bloquear(sol)
    _exigir_solicitante(usuario, sol, "enviar")
    if sol.estado not in EDITABLES_SOLICITANTE:
        raise EstadoInvalido(sol, "enviar")
    _version(sol, version)
    _exigir_requisitos(sol, al_enviar=True)

    reenvio = sol.estado == E.DEVUELTA
    if not sol.numero:
        anio, n = siguiente_solicitud()  # año de la hora local del servidor
        sol.numero = formato_solicitud(anio, n)
        sol.enviada_en = timezone.now()
        sol.original = _original(sol)
    sol.cliente = sol.proyecto.cliente  # copia: si el proyecto cambia de cliente, la solicitud no
    _cambiar(
        sol,
        E.EN_REVISION,
        usuario,
        request,
        detalle=f"{'Reenvió' if reenvio else 'Envió'} {sol.numero}",
        fecha_dispositivo=fecha_dispositivo,
    )
    publicar("solicitud.enviada", sol.pk, perfiles=[LIDER, DIRECTOR])
    return sol


@transaction.atomic
def devolver(usuario, sol, comentario, version=None, request=None):
    sol = _bloquear(sol)
    if not puede(usuario, "solicitud.revisar"):
        raise PermissionDenied("Solo la líder de servicios devuelve solicitudes.")
    if sol.estado != E.EN_REVISION:
        raise EstadoInvalido(sol, "devolver")
    _version(sol, version)
    comentario = (comentario or "").strip()
    if not comentario:
        raise ValidationError({"comentario": ["Escribe qué hay que corregir."]})
    Devolucion.objects.create(solicitud=sol, por=usuario, comentario=comentario)
    _cambiar(sol, E.DEVUELTA, usuario, request, detalle=comentario)
    publicar("solicitud.devuelta", sol.pk, usuarios=[sol.solicitante_id])
    return sol


def espera_cliente(sol):
    """Con la casilla Cotización y la opción activa en la empresa (D20), el cliente aprueba antes de autorizar."""
    return sol.tipo_cotizacion and Empresa.actual().aprobacion_cliente_con_cotizacion


@transaction.atomic
def aprobar_revision(usuario, sol, firma=None, version=None, request=None):
    """Sin firma: queda Pendiente de autorización para el director. Con firma (Q2): Autorizada.

    Con la casilla Cotización y la opción activa en la empresa (D20), antes pasa por la aprobación del cliente.
    """
    sol = _bloquear(sol)
    if not puede(usuario, "solicitud.revisar"):
        raise PermissionDenied("Solo la líder de servicios aprueba la revisión.")
    if sol.estado != E.EN_REVISION:
        raise EstadoInvalido(sol, "aprobar")
    _version(sol, version)
    _exigir_requisitos(sol)  # antes de guardar la firma: un rechazo no deja nada a medias
    if firma:
        _firma(sol, usuario, firma)
    if espera_cliente(sol):
        _cambiar(sol, E.PENDIENTE_APROBACION_CLIENTE, usuario, request, detalle="Aprobó la revisión")
    elif firma:
        _cambiar(sol, E.AUTORIZADA, usuario, request, detalle="Aprobó y firmó")
        _avisar_autorizada(sol)
    else:
        _cambiar(sol, E.PENDIENTE_AUTORIZACION, usuario, request, detalle="Aprobó la revisión")
        _avisar_pendiente(sol)
    return sol


@transaction.atomic
def marcar_aprobacion_cliente(usuario, sol, nota="", version=None, request=None):
    sol = _bloquear(sol)
    if not puede(usuario, "solicitud.revisar"):
        raise PermissionDenied("Solo la líder de servicios marca la aprobación del cliente.")
    if sol.estado != E.PENDIENTE_APROBACION_CLIENTE:
        raise EstadoInvalido(sol, "marcar la aprobación del cliente")
    _version(sol, version)
    _exigir_requisitos(sol)
    AprobacionCliente.objects.create(solicitud=sol, marcada_por=usuario, nota=(nota or "").strip())
    # #55: quien pidió la cotización sabe que el cliente la aprobó; el director ya recibe «pendiente de firma»
    publicar("solicitud.cotizacion_aprobada", sol.pk, usuarios=[sol.solicitante_id])
    if sol.autorizaciones.exists():  # ya la había firmado al aprobar la revisión
        _cambiar(sol, E.AUTORIZADA, usuario, request, detalle="El cliente aprobó")
        _avisar_autorizada(sol)
    else:
        _cambiar(sol, E.PENDIENTE_AUTORIZACION, usuario, request, detalle="El cliente aprobó")
        _avisar_pendiente(sol)
    return sol


@transaction.atomic
def firmar(usuario, sol, firma, version=None, request=None):
    """Pendiente de autorización → Autorizada. Firma la líder o el director: con una basta (D2)."""
    sol = _bloquear(sol)
    if not puede(usuario, "solicitud.firmar"):
        raise PermissionDenied("Solo la líder de servicios o el director firman la autorización.")
    if sol.estado != E.PENDIENTE_AUTORIZACION:
        raise EstadoInvalido(sol, "firmar")
    _version(sol, version)
    if not firma:
        raise ValidationError({"firma": ["Falta la firma."]})
    _exigir_requisitos(sol)
    _firma(sol, usuario, firma)
    _cambiar(sol, E.AUTORIZADA, usuario, request, detalle="Firmó la autorización")
    _avisar_autorizada(sol)
    return sol


@transaction.atomic
def cancelar(usuario, sol, motivo, version=None, request=None, fecha_dispositivo=None):
    """Siempre con motivo; el número no se reutiliza (D7). Quién y hasta cuándo: Q3."""
    sol = _bloquear(sol)
    if sol.estado not in CANCELABLES:
        raise EstadoInvalido(sol, "cancelar")
    if not _puede_cancelar(usuario, sol):
        raise PermissionDenied("No puedes cancelar esta solicitud.")
    _version(sol, version)
    motivo = (motivo or "").strip()
    if not motivo:
        raise ValidationError({"motivo": ["Escribe el motivo de la cancelación."]})
    estaba_autorizada = sol.estado == E.AUTORIZADA
    sol.motivo_cancelacion = motivo
    _cambiar(sol, E.CANCELADA, usuario, request, detalle=motivo, fecha_dispositivo=fecha_dispositivo)
    perfiles = [LIDER] + ([ALMACEN] if estaba_autorizada else [])
    publicar("solicitud.cancelada", sol.pk, usuarios=[sol.solicitante_id], perfiles=perfiles)
    return sol


# ---------------------------------------------------------------- las mueve el sistema (remisiones, #40)


@transaction.atomic
def iniciar_despacho(sol, usuario=None):
    """Autorizada → En proceso de despacho, al crear almacén la primera remisión. Repetirlo no hace nada."""
    sol = _bloquear(sol)
    if sol.estado == E.EN_PROCESO_DESPACHO:
        return sol
    if sol.estado != E.AUTORIZADA:
        raise EstadoInvalido(sol, "despachar")
    _cambiar(sol, E.EN_PROCESO_DESPACHO, usuario, None, detalle="Primera remisión")
    publicar("solicitud.en_despacho", sol.pk, usuarios=[sol.solicitante_id])
    return sol


@transaction.atomic
def volver_a_autorizada(sol, usuario=None, detalle=""):
    """En proceso de despacho → Autorizada, cuando almacén descarta la única preparación y la solicitud se queda sin
    remisiones (#40). Con alguna remisión, aunque esté anulada, no se devuelve: ya hubo despacho."""
    sol = _bloquear(sol)
    if sol.estado != E.EN_PROCESO_DESPACHO or sol.remisiones.exists():
        raise EstadoInvalido(sol, "volver a autorizada")
    _cambiar(sol, E.AUTORIZADA, usuario, None, detalle=detalle)
    return sol


@transaction.atomic
def marcar_remisionada(sol, usuario=None, detalle="Última remisión generada"):
    """En proceso de despacho → Remisionada completamente: al generar la remisión marcada como última (D5) o al
    cerrar el despacho sin otra remisión (#42)."""
    sol = _bloquear(sol)
    if sol.estado != E.EN_PROCESO_DESPACHO:
        raise EstadoInvalido(sol, "cerrar")
    _cambiar(sol, E.REMISIONADA, usuario, None, detalle=detalle)
    publicar("solicitud.remisionada", sol.pk, usuarios=[sol.solicitante_id], perfiles=[LIDER])
    return sol
