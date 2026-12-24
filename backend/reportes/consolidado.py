"""Excel consolidado con filtros (#53, §11.2, D25). Toda la regla está aquí; la API solo valida y traduce.

- Se arma cuando se pide y no se guarda (D25). Requiere conexión (D11): no hay copia local.
- Hojas: Filtros, Solicitudes, Elementos de solicitudes, Remisiones y Elementos de remisiones, cada una con su tabla
  de Excel en la fila 1 (Power Automate). Sin precios ni existencias.
- Periodo: las solicitudes por su fecha de creación; las remisiones por su fecha de generación (como el historial).
- Número de servicio: el que escribe quien solicita (`Solicitud.numero_servicio`, P10 abierta con ILUX).
- Las solicitudes son las que el perfil ve en pantalla (`visibles`), sin borradores. Las remisiones, las generadas.
- Lo histórico sale de las fotos, como en los documentos (RN9, AUD-59): una solicitud firmada, de lo que se firmó
  (`Autorizacion.contenido`); una remisión, de su versión vigente. Lo que no tiene foto (sin firmar, o anterior a que
  se guardara) usa los datos de hoy y la columna «Origen de los datos» lo dice. El estado siempre es el de hoy.
- Lo recibido, solo si la versión vigente es la firmada (RN8).
- Las consultas no dependen de cuántas remisiones haya, y no traen los PDF guardados (AUD-56).
"""

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import Exists, OuterRef, Prefetch, Q, prefetch_related_objects
from django.utils import timezone
from openpyxl import Workbook
from rest_framework.exceptions import PermissionDenied

from auditoria.models import Registro
from auditoria.servicios import registrar
from catalogo.models import Material
from configuracion.consecutivos import formato_remision
from configuracion.models import Empresa
from cuentas.permisos import puede
from proyectos.models import Cliente, Proyecto
from remisiones.documentos import vista
from remisiones.models import ElementoRemision, Remision, VersionRemision
from remisiones.services.excel import _bytes, _hoja, _local
from solicitudes.models import Solicitud

S = Solicitud.Estado
R = Remision.Estado
TOPE = 5000  # filas por hoja principal: más que eso se acota con los filtros
# Filas por hoja de elementos (AUD-57): con más, el libro tarda y ocupa mucha memoria. Ver docs/operacion/rendimiento.md
TOPE_ELEMENTOS = 25_000
ESTADOS_SOLICITUD = [e for e in S.values if e != S.EN_ELABORACION]  # los borradores no salen
ESTADOS_REMISION = [e for e in R.values if e != R.EN_PREPARACION]  # solo las generadas
FECHA = "dd/mm/yyyy hh:mm"


ORIGEN_SOLICITUD = {
    "firmada": "Como se firmó",
    "sin_firma": "Datos de hoy: sin firma",
    "firma_antigua": "Datos de hoy: se firmó antes de guardar lo firmado",
}
ORIGEN_REMISION = {
    "generada": "Como se emitió",
    "actual": "Datos de hoy: se emitió antes de guardar lo emitido",
}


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
    qs = (
        Remision.objects.exclude(estado=R.EN_PREPARACION)
        .select_related(
            "solicitud__solicitante", "proyecto", "cliente", "generada_por", "recepcion__receptor", "recepcion__version"
        )
        .defer("recepcion__pdf_oficial", "recepcion__version__pdf_oficial", "recepcion__version__contenido")
        .prefetch_related(
            Prefetch("versiones", VersionRemision.objects.filter(vigente=True).defer("pdf_oficial"), to_attr="vigentes")
        )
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


class Detalle(list):
    """Las filas de una hoja de elementos, con tope. Corta entre documentos: el que sale, sale completo."""

    corte = None  # el primer documento que ya no cupo

    def agregar(self, numero, filas):
        if self.corte is None and len(self) + len(filas) > TOPE_ELEMENTOS:
            self.corte = numero
        if self.corte is None:
            self.extend(filas)

    def avisar(self, nombre, avisos):
        if self.corte is not None:
            avisos.append(
                (f"Aviso: {nombre}", f"No caben todos: faltan los de {self.corte} en adelante. Acota los filtros.")
            )


def _acotar(qs, nombre, avisos):
    total = qs.count()
    if total > TOPE:
        avisos.append((f"Aviso: {nombre}", f"Se muestran las primeras {TOPE} de {total}. Acota los filtros."))
        return list(qs[:TOPE]), total
    return list(qs), total


def _vistas_de_solicitudes(sols):
    """{id: proyecto, cliente, solicitante, elementos y origen}: lo que se firmó o, si no hay foto, lo de hoy. Es la
    regla de `solicitudes.documentos.vista`, para muchas solicitudes con dos consultas en total."""
    from solicitudes.models import Autorizacion, ElementoSolicitud

    ids = [s.pk for s in sols]
    fotos, firmadas = {}, set()
    for sid, contenido in (
        Autorizacion.objects.filter(solicitud__in=ids).order_by("fecha", "id").values_list("solicitud_id", "contenido")
    ):
        firmadas.add(sid)
        if contenido:
            fotos.setdefault(sid, contenido)  # la primera que la tenga, como en el PDF
    elementos = {}
    sin_foto = [pk for pk in ids if pk not in fotos]
    for e in (
        ElementoSolicitud.objects.filter(solicitud__in=sin_foto).select_related("material").order_by("orden", "id")
    ):
        elementos.setdefault(e.solicitud_id, []).append(
            {
                "material": e.material_id,
                "codigo": e.material.codigo,
                "nombre": e.material.nombre,
                "unidad": e.material.unidad,
                "cantidad": e.cantidad,
                "observacion": e.observacion,
            }
        )
    vistas = {}
    for s in sols:
        if s.pk in fotos:
            vistas[s.pk] = {**fotos[s.pk], "origen": "firmada"}
            continue
        cliente = s.cliente or (s.proyecto.cliente if s.proyecto_id else None)
        vistas[s.pk] = {
            "proyecto": {"codigo": s.proyecto.codigo, "nombre": s.proyecto.nombre} if s.proyecto_id else None,
            "cliente": {"nombre": cliente.nombre} if cliente else None,
            "solicitante": _nombre(s.solicitante),
            "elementos": elementos.get(s.pk, []),
            "origen": "firma_antigua" if s.pk in firmadas else "sin_firma",
        }
    return vistas


def _completar_sin_foto(rems):
    """Las remisiones sin foto, o con una anterior a la columna «pedido», leen el catálogo y la solicitud de hoy
    (`remisiones.documentos.vista`): aquí se traen todas de una vez."""
    sin_foto = [r.vigentes[0] for r in rems if not r.vigentes[0].contenido]
    filas = ElementoRemision.objects.select_related("material").order_by("orden", "id")
    prefetch_related_objects(sin_foto, Prefetch("elementos", filas, to_attr="filas"))
    sin_pedido = [
        r for r in rems if any("pedido" not in e for e in (r.vigentes[0].contenido or {}).get("elementos", [{}]))
    ]
    prefetch_related_objects(sin_pedido, "solicitud__elementos")


def _recibidos(rems):
    """{remisión: {material: (recibido, novedad)}} de las que tienen firmada la versión vigente (RN8)."""
    from recepcion.models import RecepcionElemento
    from recepcion.servicios import firmo_la_version

    firmadas = [r.pk for r in rems if firmo_la_version(getattr(r, "recepcion", None), r.vigentes[0])]
    recibidos = {}
    for remision, material, recibido, novedad in RecepcionElemento.objects.filter(
        recepcion__remision__in=firmadas
    ).values_list("recepcion__remision_id", "elemento__material_id", "recibido", "novedad"):
        recibidos.setdefault(remision, {})[material] = (recibido, novedad)
    return recibidos


def consolidado(usuario, f, request=None):
    """El libro de Excel con los filtros ya validados (ver la API), y si quedó acotado por su tamaño. Queda en la
    bitácora con sus filtros."""
    if not puede(usuario, "reportes.ver"):
        raise PermissionDenied("Tu perfil no ve reportes.")
    avisos = []
    sols, n_sols = _acotar(
        solicitudes(usuario, f).select_related("proyecto__cliente", "cliente", "solicitante"), "solicitudes", avisos
    )
    rems, n_rems = _acotar(remisiones(f), "remisiones", avisos)
    materiales = set(f.get("materiales") or [])
    descripcion = _descripcion(f)

    fila_sol, fila_el_sol = [], Detalle()
    vistas = _vistas_de_solicitudes(sols)
    for s in sols:
        d = vistas[s.pk]
        fila_sol.append(
            [
                s.numero or "",
                s.get_estado_display(),
                s.numero_servicio,
                (d["proyecto"] or {}).get("codigo", ""),
                (d["proyecto"] or {}).get("nombre", ""),
                (d["cliente"] or {}).get("nombre", ""),
                d["solicitante"],
                _local(s.creada_en),
                _local(s.enviada_en),
                s.fecha_requerida,
                len(d["elementos"]),
                ORIGEN_SOLICITUD[d["origen"]],
            ]
        )
        fila_el_sol.agregar(
            s.numero,
            [
                [s.numero or "", e["codigo"], e["nombre"], e["unidad"], Decimal(e["cantidad"]), e["observacion"]]
                for e in d["elementos"]
                if not materiales or e["material"] in materiales
            ],
        )

    fila_rem, fila_el_rem = [], Detalle()
    empresa = Empresa.actual()  # una vez: `numero_texto` la leería en cada fila
    _completar_sin_foto(rems)
    recibidos_de = _recibidos(rems)
    for r in rems:
        rec = getattr(r, "recepcion", None)
        v = r.vigentes[0]
        d = vista(r, v, empresa)
        numero = formato_remision(r.numero, empresa)
        fila_rem.append(
            [
                numero,
                v.numero,
                r.get_estado_display(),
                r.solicitud.numero or "",
                r.solicitud.numero_servicio,
                (d["proyecto"] or {}).get("codigo", ""),
                (d["proyecto"] or {}).get("nombre", ""),
                (d["cliente"] or {}).get("nombre", ""),
                d["solicitante"],
                _local(r.generada_en),
                d["generada_por"],
                r.conductor,
                _local(r.despachada_en),
                _nombre(rec.receptor) if rec else "",
                _local(rec.firmada_en_dispositivo or rec.recibida_en) if rec else None,
                rec.version.numero if rec else None,
                ("Sí" if rec.con_novedades else "No") if rec else "",
                ORIGEN_REMISION[d["origen"]],
            ]
        )
        recibidos, propias = recibidos_de.get(r.pk, {}), []
        for e in d["elementos"]:
            if materiales and e["material"] not in materiales:
                continue
            recibido, novedad = recibidos.get(e["material"], (None, ""))
            propias.append(
                [
                    numero,
                    v.numero,
                    e["codigo"],
                    e["nombre"],
                    e["unidad"],
                    Decimal(e["cantidad"]),
                    recibido,
                    Decimal(e["pendiente"]) if e.get("pendiente") not in (None, "") else None,
                    novedad,
                ]
            )
        fila_el_rem.agregar(numero, propias)
    fila_el_sol.avisar("elementos de solicitudes", avisos)
    fila_el_rem.avisar("elementos de remisiones", avisos)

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
            "Origen de los datos",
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
            "Recibida por (nombre actual)",
            "Recibida el",
            "Versión firmada",
            "Con novedades",
            "Origen de los datos",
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
    return _bytes(wb), bool(avisos)
