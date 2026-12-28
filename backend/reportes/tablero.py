"""Tablero de gestión de la directora (D32, #293): cómo van las solicitudes y las remisiones, en una sola consulta.

- Solo lee: no cambia estados ni reglas. Lo ve quien puede `tablero.ver`.
- Cada cifra lleva el filtro de la lista que abre y se cuenta con ese mismo filtro (`solicitudes.filtros` y
  `remisiones.filtros`): el número y el total de la lista coinciden siempre.
- Proyecto y cliente aplican a todo; el periodo, solo a «En el periodo». Los días son de Colombia (TIME_ZONE).
- Se agrega en la base, con un número fijo de consultas y sin leer PDF ni firmas.
"""

import datetime

from django.db.models import Aggregate, Case, Count, DurationField, F, Prefetch, Subquery, When
from django.db.models.functions import Coalesce, TruncWeek
from django.utils import timezone

from cuentas.permisos import exigir
from recepcion.models import Recepcion, RecepcionElemento
from remisiones import despacho
from remisiones import filtros as filtros_remision
from remisiones.models import Remision
from solicitudes import filtros as filtros_solicitud
from solicitudes.historia import cambios_a
from solicitudes.models import Solicitud

S = Solicitud.Estado
R = Remision.Estado
DIAS_ATASCO = 3  # desde cuántos días quieta en su estado se muestra como atasco (por confirmar con la directora)
MAX_ATASCOS = 8
MAX_NOVEDADES = 5
REMISIONES_AHORA = [R.GENERADA, R.DESPACHADA, R.PENDIENTE_ENTREGA]
SOLICITUDES, REMISIONES = "solicitudes", "remisiones"  # la lista que abre cada cifra


class Mediana(Aggregate):
    function = "PERCENTILE_CONT"
    template = "%(function)s(0.5) WITHIN GROUP (ORDER BY %(expressions)s)"
    output_field = DurationField()


def rango(periodo, desde=None, hasta=None):
    """(desde, hasta) del periodo, con el día de hoy en Colombia."""
    hoy = timezone.localdate()
    if periodo == "fechas":
        return desde, hasta
    if periodo == "semana":
        return hoy - datetime.timedelta(days=hoy.weekday()), hoy  # desde el lunes
    return hoy.replace(day=1), hoy


def _en_texto(filtro):
    """El filtro como va en la dirección de la lista: estados separados por comas y fechas AAAA-MM-DD."""
    return {k: ",".join(v) if isinstance(v, list) else str(v) for k, v in filtro.items()}


def _cifras(base, ambito, lista, condicion, definiciones):
    """`definiciones`: [(clave, filtro)]. Una sola consulta para todas las de la misma lista."""
    n = base.aggregate(**{clave: Count("pk", filter=condicion(filtro)) for clave, filtro in definiciones})
    return {
        clave: {"valor": n[clave], "lista": lista, "filtro": _en_texto({**filtro, **ambito})}
        for clave, filtro in definiciones
    }


def _atascos(sols, rems, hoy):
    """Lo que lleva más días quieto en su estado. De la solicitud, desde su último cambio de estado (bitácora); de la
    remisión, desde la fecha de ese estado. `actualizada_en` no sirve: cambia con cualquier edición."""
    limite = hoy - datetime.timedelta(days=DIAS_ATASCO)
    ultimo = cambios_a().order_by("-fecha", "-id").values("fecha")[:1]
    s = sols.filter(estado__in=filtros_solicitud.EN_CURSO).annotate(
        quieta=Coalesce(Subquery(ultimo), "enviada_en", "creada_en")
    )
    r = rems.filter(estado__in=REMISIONES_AHORA).annotate(
        quieta=Case(
            When(estado=R.GENERADA, then=F("generada_en")),
            When(estado=R.DESPACHADA, then=F("despachada_en")),
            default=F("no_entregada_en"),
        )
    )
    s, r = (qs.filter(quieta__date__lte=limite).order_by("quieta", "pk") for qs in (s, r))
    filas = [
        {
            "tipo": tipo,
            "id": str(x["pk"]),
            "numero": x["numero"],
            "proyecto": x["proyecto__nombre"] or "",
            "estado": x["estado"],
            "estado_nombre": estados(x["estado"]).label,
            "dias": (hoy - timezone.localdate(x["quieta"])).days,
            "quieta": x["quieta"],
        }
        for tipo, estados, qs in (("solicitud", S, s), ("remision", R, r))
        for x in qs.values("pk", "numero", "proyecto__nombre", "estado", "quieta")[:MAX_ATASCOS]
    ]
    filas.sort(key=lambda x: x["quieta"])
    return {"dias": DIAS_ATASCO, "total": s.count() + r.count(), "filas": filas[:MAX_ATASCOS]}


def _tiempos(sols, rems, desde, hasta):
    """Medianas de lo que se autorizó y de lo que se recibió en el periodo, y con cuántas se calculó."""
    primera = cambios_a(S.AUTORIZADA).order_by("fecha", "id").values("fecha")[:1]
    a = (
        sols.filter(enviada_en__isnull=False)
        .annotate(fin=Subquery(primera))
        .filter(fin__date__gte=desde, fin__date__lte=hasta)
        .aggregate(n=Count("pk"), mediana=Mediana(F("fin") - F("enviada_en")))
    )
    b = (
        rems.filter(filtros_remision.condicion({"recibida_desde": desde, "recibida_hasta": hasta}))
        .annotate(fin=filtros_remision.momento_recibida())
        .filter(despachada_en__lte=F("fin"))  # un celular con la hora mal puesta no daña el dato
        .aggregate(n=Count("pk"), mediana=Mediana(F("fin") - F("despachada_en")))
    )
    return {
        clave: {
            "segundos": None if x["mediana"] is None else int(x["mediana"].total_seconds()),
            "calculado_con": x["n"],
        }
        for clave, x in (("enviada_a_autorizada", a), ("despachada_a_recibida", b))
    }


def _semanas(sols, rems, desde, hasta):
    """Solicitudes enviadas y remisiones recibidas por semana (de lunes a domingo), dentro del periodo."""

    def por_semana(qs, momento):
        filas = qs.annotate(semana=TruncWeek(momento)).order_by("semana").values("semana").annotate(n=Count("pk"))
        return {timezone.localdate(f["semana"]): f["n"] for f in filas}

    enviadas = por_semana(
        sols.filter(filtros_solicitud.condicion({"enviada_desde": desde, "enviada_hasta": hasta})), "enviada_en"
    )
    recibidas = por_semana(
        rems.filter(filtros_remision.condicion({"recibida_desde": desde, "recibida_hasta": hasta})),
        filtros_remision.momento_recibida(),
    )
    lunes = desde - datetime.timedelta(days=desde.weekday())
    semanas = [lunes + datetime.timedelta(weeks=i) for i in range((hasta - lunes).days // 7 + 1)]
    return [
        {
            "desde": max(x, desde),
            "hasta": min(x + datetime.timedelta(days=6), hasta),
            "enviadas": enviadas.get(x, 0),
            "recibidas": recibidas.get(x, 0),
        }
        for x in semanas
    ]


def _novedades(ambito):
    """Las recepciones con novedad más recientes: qué se reportó de cada elemento, con el nombre de lo que se firmó."""
    de_la_remision = {f"remision__{k}_id": v for k, v in ambito.items()}
    recepciones = (
        Recepcion.objects.filter(con_novedades=True, **de_la_remision)
        .select_related("remision__proyecto", "version", "receptor")
        .only(
            "receptor_nombre",
            "receptor__first_name",
            "receptor__last_name",
            "receptor__username",
            "firmada_en_dispositivo",
            "recibida_en",
            "version__contenido",
            "remision__numero",
            "remision__proyecto__nombre",
        )
        .prefetch_related(
            Prefetch(
                "elementos",
                RecepcionElemento.objects.filter(resultado=RecepcionElemento.Resultado.NOVEDAD).select_related(
                    "elemento__material"
                ),
                "con_novedad",
            )
        )
        .order_by("-recibida_en")[:MAX_NOVEDADES]
    )
    filas = []
    for rec in recepciones:
        foto = {e["material"]: e for e in (rec.version.contenido or {}).get("elementos", [])}
        filas.append(
            {
                "remision": str(rec.remision_id),
                "numero": rec.remision.numero,
                "proyecto": rec.remision.proyecto.nombre,
                "recibio": rec.firmante,
                "fecha": rec.firmada_en_dispositivo or rec.recibida_en,
                "elementos": [
                    {
                        "nombre": foto.get(x.elemento.material_id, {}).get("nombre", x.elemento.material.nombre),
                        "enviado": str(x.elemento.cantidad),
                        "recibido": str(x.recibido),
                        "novedad": x.novedad,
                    }
                    for x in rec.con_novedad
                ],
            }
        )
    return filas


def tablero(usuario, f):
    """`f`, ya validado por la API: `periodo` (semana, mes o fechas), `desde`, `hasta`, `proyecto`, `cliente`."""
    exigir(usuario, "tablero.ver", "Tu perfil no ve el tablero.")
    from solicitudes.views import visibles  # la misma regla de la pantalla (quién ve qué solicitud)

    hoy = timezone.localdate()
    desde, hasta = rango(f["periodo"], f.get("desde"), f.get("hasta"))
    ambito = {k: f[k] for k in ("proyecto", "cliente") if f.get(k)}
    sols = visibles(usuario).filter(filtros_solicitud.condicion(ambito))
    rems = despacho.visibles(usuario).filter(filtros_remision.condicion(ambito))

    def dias(prefijo, **mas):
        return {f"{prefijo}desde": desde, f"{prefijo}hasta": hasta, **mas}

    de_sols = _cifras(
        sols,
        ambito,
        SOLICITUDES,
        filtros_solicitud.condicion,
        [("firma", {"estado": [S.PENDIENTE_AUTORIZACION]}), ("vence", {"vence": "1"})]
        + [(e.value, {"estado": [e]}) for e in filtros_solicitud.EN_CURSO]
        + [("enviadas", dias("enviada_")), ("remisionadas", dias("remisionada_")), ("canceladas", dias("cancelada_"))],
    )
    de_rems = _cifras(
        rems,
        ambito,
        REMISIONES,
        filtros_remision.condicion,
        [(e.value, {"estado": [e]}) for e in REMISIONES_AHORA]
        + [
            ("generadas", dias("")),
            ("recibidas", dias("recibida_")),
            ("con_novedades", dias("recibida_", estado=[R.RECIBIDA_NOVEDADES])),
            ("anuladas", dias("anulada_")),
        ],
    )

    def por_estado(cifras, estados):
        return [{"estado": e.value, "estado_nombre": e.label, **cifras[e.value]} for e in estados]

    return {
        "hoy": hoy,
        "atencion": {
            "firma": de_sols["firma"],
            "vence": {"dias": filtros_solicitud.DIAS_POR_VENCER, **de_sols["vence"]},
        },
        "solicitudes": por_estado(de_sols, filtros_solicitud.EN_CURSO),
        "remisiones": por_estado(de_rems, REMISIONES_AHORA),
        "atascos": _atascos(sols, rems, hoy),
        "novedades": _novedades(ambito),
        "periodo": {
            "desde": desde,
            "hasta": hasta,
            **{k: de_sols[k] for k in ("enviadas", "remisionadas", "canceladas")},
            **{k: de_rems[k] for k in ("generadas", "recibidas", "con_novedades", "anuladas")},
            "tiempos": _tiempos(sols, rems, desde, hasta),
            "semanas": _semanas(sols, rems, desde, hasta),
        },
    }
