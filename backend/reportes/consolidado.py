"""Excel consolidado con filtros (#53, §11.2, D25). Toda la regla está aquí; la API solo valida y traduce.

- Se arma cuando se pide y no se guarda (D25). Requiere conexión (D11): no hay copia local.
- Hojas: Filtros, Solicitudes, Elementos de solicitudes, Remisiones y Elementos de remisiones, cada una con su tabla
  de Excel en la fila 1 (Power Automate). Sin precios ni existencias.
- Periodo: las solicitudes por su fecha de creación; las remisiones por su fecha de generación (como el historial).
- Número de servicio: el que escribe quien solicita (`Solicitud.numero_servicio`, P10 abierta con ILUX).
- Las solicitudes son las que el perfil ve en pantalla (`visibles`), sin borradores. Las remisiones, las generadas.
- Los elementos de cada remisión salen de la foto de su versión vigente (RN9); lo recibido, solo si esa versión es
  la firmada (RN8).
"""

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import Exists, OuterRef, Q
from django.utils import timezone
from openpyxl import Workbook
from rest_framework.exceptions import PermissionDenied

from auditoria.models import Registro
from auditoria.servicios import registrar
from catalogo.models import Material
from cuentas.permisos import puede
from proyectos.models import Cliente, Proyecto
from remisiones.documentos import vista
from remisiones.models import Remision
from remisiones.services.excel import _bytes, _hoja, _local
from solicitudes.models import Solicitud

S = Solicitud.Estado
R = Remision.Estado
TOPE = 5000  # filas por hoja principal: más que eso se acota con los filtros
ESTADOS_SOLICITUD = [e for e in S.values if e != S.EN_ELABORACION]  # los borradores no salen
ESTADOS_REMISION = [e for e in R.values if e != R.EN_PREPARACION]  # solo las generadas
FECHA = "dd/mm/yyyy hh:mm"


def _nombre(u):
    return (u.get_full_name() or u.username) if u else ""


def personas(usuario):
    """Para los filtros de la pantalla: quiénes han pedido y quiénes han recibido (id y nombre, nada más)."""
    if not puede(usuario, "reportes.ver"):
        raise PermissionDenied("Tu perfil no ve reportes.")
    User = get_user_model()

    def lista(qs):
        return [{"id": u.pk, "nombre": _nombre(u)} for u in qs.distinct().order_by("first_name", "username")]

    return {
        "solicitantes": lista(
            User.objects.filter(solicitudes__isnull=False).exclude(solicitudes__estado=S.EN_ELABORACION)
        ),
        "receptores": lista(User.objects.filter(recepciones__isnull=False)),
    }


def solicitudes(usuario, f):
    from solicitudes.views import visibles  # la misma regla de la pantalla (quién ve qué solicitud)

    qs = visibles(usuario).exclude(estado=S.EN_ELABORACION)
    if f.get("desde"):
        qs = qs.filter(creada_en__date__gte=f["desde"])
    if f.get("hasta"):
        qs = qs.filter(creada_en__date__lte=f["hasta"])
    if f.get("proyecto"):
        qs = qs.filter(proyecto_id=f["proyecto"])
    if f.get("cliente"):
        qs = qs.filter(Q(cliente_id=f["cliente"]) | Q(cliente__isnull=True, proyecto__cliente_id=f["cliente"]))
    if f.get("solicitante"):
        qs = qs.filter(solicitante_id=f["solicitante"])
    if f.get("servicio"):
        qs = qs.filter(numero_servicio=f["servicio"])
    # Conductor y receptor son de la remisión: quedan las solicitudes que tienen UNA remisión que cumple los dos
    # (AUD-55). Con un .filter() por cada uno, el conductor podía ser de una remisión y el receptor de otra.
    de_la_remision = {}
    if f.get("conductor"):
        de_la_remision["conductor__icontains"] = f["conductor"]
    if f.get("receptor"):
        de_la_remision["recepcion__receptor_id"] = f["receptor"]
    if de_la_remision:
        qs = qs.filter(Exists(Remision.objects.filter(solicitud=OuterRef("pk"), **de_la_remision)))
    estados = [e for e in f.get("estado", []) if e in ESTADOS_SOLICITUD]
    if estados:
        qs = qs.filter(estado__in=estados)
    if f.get("materiales"):
        qs = qs.filter(elementos__material_id__in=f["materiales"])
    return qs.distinct().order_by("creada_en")


def remisiones(f):
    qs = Remision.objects.exclude(estado=R.EN_PREPARACION).select_related(
        "solicitud__solicitante", "proyecto", "cliente", "generada_por", "recepcion__receptor", "recepcion__version"
    )
    if f.get("desde"):
        qs = qs.filter(generada_en__date__gte=f["desde"])
    if f.get("hasta"):
        qs = qs.filter(generada_en__date__lte=f["hasta"])
    if f.get("proyecto"):
        qs = qs.filter(proyecto_id=f["proyecto"])
    if f.get("cliente"):
        qs = qs.filter(cliente_id=f["cliente"])
    if f.get("solicitante"):
        qs = qs.filter(solicitud__solicitante_id=f["solicitante"])
    if f.get("servicio"):
        qs = qs.filter(solicitud__numero_servicio=f["servicio"])
    if f.get("conductor"):
        qs = qs.filter(conductor__icontains=f["conductor"])
    if f.get("receptor"):
        qs = qs.filter(recepcion__receptor_id=f["receptor"])
    estados = [e for e in f.get("estado", []) if e in ESTADOS_REMISION]
    if estados:
        qs = qs.filter(estado__in=estados)
    if f.get("materiales"):
        qs = qs.filter(versiones__vigente=True, versiones__elementos__material_id__in=f["materiales"])
    return qs.distinct().order_by("generada_en")


def _descripcion(f):
    """Los filtros en palabras, para la hoja Filtros y la bitácora."""
    User = get_user_model()

    def nombre(modelo, pk, campo="nombre"):
        o = modelo.objects.filter(pk=pk).first()
        return (_nombre(o) if modelo is User else getattr(o, campo)) if o else f"(no existe: {pk})"

    filas = []
    if f.get("desde") or f.get("hasta"):
        filas.append(("Periodo", f"{f.get('desde') or '…'} a {f.get('hasta') or '…'}"))
    if f.get("proyecto"):
        filas.append(("Proyecto", nombre(Proyecto, f["proyecto"])))
    if f.get("cliente"):
        filas.append(("Cliente", nombre(Cliente, f["cliente"])))
    if f.get("solicitante"):
        filas.append(("Solicitante", nombre(User, f["solicitante"])))
    if f.get("receptor"):
        filas.append(("Receptor", nombre(User, f["receptor"])))
    if f.get("conductor"):
        filas.append(("Conductor contiene", f["conductor"]))
    if f.get("servicio"):
        filas.append(("Número de servicio", f["servicio"]))
    if f.get("estado"):
        etiquetas = dict(S.choices) | dict(R.choices)
        filas.append(("Estado", ", ".join(etiquetas[e] for e in f["estado"])))
    if f.get("materiales"):
        mats = Material.objects.filter(pk__in=f["materiales"]).order_by("codigo")
        filas.append(("Materiales", ", ".join(f"{m.codigo} {m.nombre}" for m in mats)))
    return filas


def _acotar(qs, nombre, avisos):
    total = qs.count()
    if total > TOPE:
        avisos.append((f"Aviso: {nombre}", f"Se muestran las primeras {TOPE} de {total}. Acota los filtros."))
        return list(qs[:TOPE]), total
    return list(qs), total


def consolidado(usuario, f, request=None):
    """El libro de Excel con los filtros ya validados (ver la API). Queda en la bitácora con sus filtros."""
    if not puede(usuario, "reportes.ver"):
        raise PermissionDenied("Tu perfil no ve reportes.")
    from recepcion.servicios import firmo_la_version

    avisos = []
    sols, n_sols = _acotar(
        solicitudes(usuario, f).select_related("proyecto__cliente", "cliente", "solicitante"), "solicitudes", avisos
    )
    rems, n_rems = _acotar(remisiones(f), "remisiones", avisos)
    materiales = set(f.get("materiales") or [])
    descripcion = _descripcion(f)

    fila_sol, fila_el_sol = [], []
    elementos = {}
    if sols:
        from solicitudes.models import ElementoSolicitud

        for e in (
            ElementoSolicitud.objects.filter(solicitud__in=sols).select_related("material").order_by("orden", "id")
        ):
            elementos.setdefault(e.solicitud_id, []).append(e)
    for s in sols:
        cliente = s.cliente or (s.proyecto.cliente if s.proyecto_id else None)
        propios = elementos.get(s.pk, [])
        fila_sol.append(
            [
                s.numero or "",
                s.get_estado_display(),
                s.numero_servicio,
                s.proyecto.codigo if s.proyecto_id else "",
                s.proyecto.nombre if s.proyecto_id else "",
                cliente.nombre if cliente else "",
                _nombre(s.solicitante),
                _local(s.creada_en),
                _local(s.enviada_en),
                s.fecha_requerida,
                len(propios),
            ]
        )
        for e in propios:
            if materiales and e.material_id not in materiales:
                continue
            fila_el_sol.append(
                [s.numero or "", e.material.codigo, e.material.nombre, e.material.unidad, e.cantidad, e.observacion]
            )

    fila_rem, fila_el_rem = [], []
    for r in rems:
        rec = getattr(r, "recepcion", None)
        v = r.versiones.defer("pdf_oficial").get(vigente=True)
        d = vista(r, v)
        fila_rem.append(
            [
                r.numero_texto,
                v.numero,
                r.get_estado_display(),
                r.solicitud.numero or "",
                r.solicitud.numero_servicio,
                getattr(r.proyecto, "codigo", ""),
                r.proyecto.nombre,
                r.cliente.nombre if r.cliente_id else "",
                _nombre(r.solicitud.solicitante),
                _local(r.generada_en),
                _nombre(r.generada_por),
                r.conductor,
                _local(r.despachada_en),
                _nombre(rec.receptor) if rec else "",
                _local(rec.firmada_en_dispositivo or rec.recibida_en) if rec else None,
                rec.version.numero if rec else None,
                ("Sí" if rec.con_novedades else "No") if rec else "",
            ]
        )
        recibidos = {}
        if firmo_la_version(rec, v):  # RN8: lo recibido solo vale para la versión firmada
            recibidos = {x.elemento.material_id: x for x in rec.elementos.select_related("elemento")}
        for e in d["elementos"]:
            if materiales and e["material"] not in materiales:
                continue
            x = recibidos.get(e["material"])
            fila_el_rem.append(
                [
                    r.numero_texto,
                    v.numero,
                    e["codigo"],
                    e["nombre"],
                    e["unidad"],
                    Decimal(e["cantidad"]),
                    x.recibido if x else None,
                    Decimal(e["pendiente"]) if e.get("pendiente") not in (None, "") else None,
                    x.novedad if x else "",
                ]
            )

    datos = [
        ("Documento", "Excel consolidado de solicitudes y remisiones"),
        ("Generado por", _nombre(usuario)),
        ("Generado el", _local(timezone.now())),
        *(descripcion or [("Filtros", "Ninguno")]),
        ("Solicitudes", n_sols),
        ("Remisiones", n_rems),
        *avisos,
        ("Periodo de las solicitudes", "Fecha de creación"),
        ("Periodo de las remisiones", "Fecha de generación"),
    ]
    wb = Workbook()
    wb.remove(wb.active)
    _hoja(wb, "Filtros", "Filtros", ["Dato", "Valor"], datos, formatos=None)
    _hoja(
        wb,
        "Solicitudes",
        "Solicitudes",
        [
            "Número",
            "Estado",
            "Número de servicio",
            "Código del proyecto",
            "Proyecto",
            "Cliente",
            "Solicitante",
            "Creada el",
            "Enviada el",
            "Fecha requerida",
            "Ítems",
        ],
        fila_sol,
        formatos={"Creada el": FECHA, "Enviada el": FECHA, "Fecha requerida": "dd/mm/yyyy"},
    )
    _hoja(
        wb,
        "Elementos de solicitudes",
        "ElementosSolicitudes",
        ["Solicitud", "Código", "Material", "Und", "Cantidad", "Observación"],
        fila_el_sol,
        anchos={"Material": 36},
    )
    _hoja(
        wb,
        "Remisiones",
        "Remisiones",
        [
            "Número",
            "Versión vigente",
            "Estado",
            "Solicitud",
            "Número de servicio",
            "Código del proyecto",
            "Proyecto",
            "Cliente",
            "Solicitante",
            "Generada el",
            "Generada por",
            "Conductor",
            "Despachada el",
            "Recibida por",
            "Recibida el",
            "Versión firmada",
            "Con novedades",
        ],
        fila_rem,
        formatos={"Generada el": FECHA, "Despachada el": FECHA, "Recibida el": FECHA},
    )
    _hoja(
        wb,
        "Elementos de remisiones",
        "ElementosRemisiones",
        ["Remisión", "Versión", "Código", "Material", "Und", "E", "R", "P", "Novedad"],
        fila_el_rem,
        anchos={"Material": 36, "Novedad": 36},
    )
    registrar(
        Registro.Accion.GENERAR,
        usuario=usuario,
        detalle="Excel consolidado",
        cambios={"filtros": {k: v for k, v in descripcion} or None, "solicitudes": n_sols, "remisiones": n_rems},
        request=request,
    )
    return _bytes(wb)
