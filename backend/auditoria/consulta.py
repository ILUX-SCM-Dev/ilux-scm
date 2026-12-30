"""Consulta de la bitácora (§12, #54). Solo lectura: aquí nada escribe en `Registro`, y consultar no queda registrado.

La regla de quién consulta vive aquí (capa de servicios): `bitacora.ver` (Líder, Director y Administrador, matriz de
docs/diseno/03-permisos.md). La API y la pantalla la repiten como comodidad.
"""

import datetime

from django.apps import apps
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import timezone
from django.utils.text import capfirst

from cuentas.permisos import exigir

from .models import Registro

# Valor del filtro de tipo para lo que no tiene objeto: inicios de sesión, intentos fallidos, exportaciones
SISTEMA = "sistema"
# Cómo se llama cada tipo en la pantalla. Los modelos no tienen `verbose_name` con tildes y ponérselo pediría
# migraciones; lo que no está aquí usa su `verbose_name`.
NOMBRES_MODELO = {
    "solicitudes.Solicitud": "Solicitud",
    "remisiones.Remision": "Remisión",
    "recepcion.Recepcion": "Recepción",
    "catalogo.Material": "Elemento del catálogo",
    "proyectos.Proyecto": "Proyecto",
    "proyectos.Cliente": "Cliente",
    "auth.User": "Usuario",
    "configuracion.Empresa": "Configuración de la empresa",
    "configuracion.Unidad": "Unidad",
    "configuracion.Consecutivo": "Consecutivo",
}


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


def _inicio_del_dia(dia):
    """Medianoche de ese día en la hora de Colombia (TIME_ZONE). Comparar con un rango, y no con `fecha__date`, deja
    que la base use el índice de `fecha`."""
    return timezone.make_aware(datetime.datetime.combine(dia, datetime.time.min))


def bitacora(usuario, f):
    """Bitácora general con filtros (#166), del más nuevo al más viejo. `f` ya viene validado por la API: `usuario`
    (id), `accion` (lista), `modelo` (etiqueta o SISTEMA), `objeto` (id exacto), `q` (texto), `desde` y `hasta`."""
    _exigir(usuario)
    qs = Registro.objects.select_related("usuario")
    if f.get("usuario"):
        qs = qs.filter(usuario_id=f["usuario"])
    if f.get("accion"):
        qs = qs.filter(accion__in=f["accion"])
    if f.get("modelo"):
        qs = qs.filter(modelo="" if f["modelo"] == SISTEMA else f["modelo"])
    if f.get("objeto"):
        qs = qs.filter(objeto_id=f["objeto"])
    q = (f.get("q") or "").strip()
    if q:
        qs = qs.filter(Q(objeto_texto__busca=q) | Q(usuario_texto__busca=q) | Q(detalle__busca=q))
    if f.get("desde"):
        qs = qs.filter(fecha__gte=_inicio_del_dia(f["desde"]))
    if f.get("hasta"):
        qs = qs.filter(fecha__lt=_inicio_del_dia(f["hasta"] + datetime.timedelta(days=1)))
    return qs.order_by("-fecha", "-id")  # estable: la paginación no repite ni salta filas


def es_modelo(valor):
    """¿El filtro de tipo nombra algo que la bitácora puede tener?"""
    if valor == SISTEMA:
        return True
    try:
        apps.get_model(valor)
    except (LookupError, ValueError):
        return False
    return True


def nombre_modelo(etiqueta):
    if not etiqueta:
        return "Sesión y sistema"
    if etiqueta in NOMBRES_MODELO:
        return NOMBRES_MODELO[etiqueta]
    try:
        return capfirst(str(apps.get_model(etiqueta)._meta.verbose_name))
    except (LookupError, ValueError):
        return etiqueta


def _por_nombre(d):
    return d["nombre"].lower()


def opciones(usuario):
    """Lo que necesita el formulario de filtros: las acciones, los tipos que aparecen en la bitácora y las personas
    que aparecen (también las desactivadas: su historial sigue ahí)."""
    _exigir(usuario)
    etiquetas = Registro.objects.order_by().values_list("modelo", flat=True).distinct()
    ids = Registro.objects.exclude(usuario=None).order_by().values_list("usuario_id", flat=True).distinct()
    personas = get_user_model().objects.filter(pk__in=ids)
    return {
        "acciones": [{"valor": v, "nombre": n} for v, n in Registro.Accion.choices],
        "modelos": sorted(({"valor": e or SISTEMA, "nombre": nombre_modelo(e)} for e in etiquetas), key=_por_nombre),
        "personas": sorted(
            ({"id": u.pk, "nombre": u.get_full_name() or u.username, "activo": u.is_active} for u in personas),
            key=_por_nombre,
        ),
    }


def nombre_de(r):
    if r.usuario is None:
        return r.usuario_texto or "Sistema"
    return r.usuario.get_full_name() or r.usuario.username


_CON_PARES = {Registro.Accion.MODIFICAR, Registro.Accion.CONFIGURAR}


def _en_palabras(v):
    if v is None or v == "" or v == []:
        return "—"
    if isinstance(v, bool):
        return "Sí" if v else "No"
    if isinstance(v, list):
        return ", ".join(_en_palabras(x) for x in v)
    if isinstance(v, dict):  # las llaves foráneas se guardan como {id, texto}
        return v["texto"] if "texto" in v else "; ".join(f"{k}: {_en_palabras(x)}" for k, x in v.items())
    return str(v)


def cambios_en_texto(r):
    """Qué cambió, en una celda (AUD-138): «nombre: CABLE 12 → CABLE 14». Con la misma regla que la pantalla
    (`lineasDeCambios` en historialDatos.js) para saber cuándo son [antes, después]. Sin lo vacío ni las huellas."""
    lineas = []
    for campo, v in (r.cambios or {}).items():
        if v in (None, "", [], {}) or campo.endswith("sha256"):
            continue
        par = isinstance(v, list) and len(v) == 2 and campo not in ("quedo_pendiente", "novedades")
        if par and (r.accion in _CON_PARES or campo in ("estado", "conductor") or any(x is None for x in v)):
            texto = f"{_en_palabras(v[0])} → {_en_palabras(v[1])}"
        else:
            texto = _en_palabras(v)
        lineas.append(f"{campo.replace('_', ' ')}: {texto}")
    return "\n".join(lineas)


def fila(r, completa=False):
    """Lo que ve la pantalla de cada registro. El historial de un documento (#165) no lleva IP ni dispositivo; la
    bitácora general (#166, `completa`) sí, con el objeto y la hora del celular si se hizo sin señal (D11)."""
    d = {
        "fecha": r.fecha,
        "usuario_nombre": nombre_de(r),
        "accion": r.accion,
        "accion_nombre": r.get_accion_display(),
        "cambios": r.cambios,
        "detalle": r.detalle,
    }
    if completa:
        d.update(
            id=r.pk,
            fecha_dispositivo=r.fecha_dispositivo,
            modelo=r.modelo,
            modelo_nombre=nombre_modelo(r.modelo),
            objeto_id=r.objeto_id,
            objeto_texto=r.objeto_texto,
            ip=r.ip,
            dispositivo=r.dispositivo,
        )
    return d
