"""Exportación completa de los datos en un Excel (#67, D19): la empresa saca su información sin llamar al equipo.

Una hoja por tipo de dato. Nunca incluye contraseñas ni imágenes de firmas (solo quién firmó y cuándo). Las consultas
dejan por fuera los PDF guardados: vendrían una vez por fila y llenarían la memoria (AUD-65).
"""

from io import BytesIO

from django.contrib.auth import get_user_model
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Font

from auditoria.models import Registro
from catalogo.models import Material
from configuracion.consecutivos import formato_remision
from configuracion.models import Empresa, Unidad
from cuentas.permisos import PERFILES
from proyectos.models import Cliente, Proyecto
from recepcion.models import RecepcionElemento
from remisiones.models import ElementoRemision, Remision
from reportes.excel_seguro import agregar_fila, texto_excel


def _f(valor):
    """Fechas en hora de Colombia y sin zona (Excel no las entiende con zona)."""
    if hasattr(valor, "tzinfo") and valor.tzinfo is not None:
        return timezone.localtime(valor).replace(tzinfo=None)
    return valor


def _hoja(wb, titulo, encabezados, filas):
    ws = wb.create_sheet(titulo)
    agregar_fila(ws, encabezados)
    for c in ws[1]:
        c.font = Font(bold=True)
    ws.freeze_panes = "A2"
    for fila in filas:
        agregar_fila(ws, [_f(v) for v in fila])
    for i, enc in enumerate(encabezados, start=1):
        ws.column_dimensions[ws.cell(1, i).column_letter].width = max(12, min(45, len(enc) + 4))


def exportar_todo():
    e = Empresa.actual()
    wb = Workbook()
    wb.remove(wb.active)
    wb.properties.creator = texto_excel(e.nombre)

    _hoja(
        wb,
        "Empresa",
        ["Dato", "Valor"],
        [
            ("Nombre", e.nombre),
            ("NIT", e.nit),
            ("Dirección", e.direccion),
            ("Teléfono", e.telefono),
            ("Correo", e.correo),
            ("Formato de remisión", e.formato_remision_codigo),
            ("Versión del formato", e.formato_remision_version),
            ("Vigencia del formato", e.formato_remision_vigencia),
            ("Formato de solicitud", e.formato_solicitud_codigo),
            ("Versión del formato de solicitud", e.formato_solicitud_version),
            ("Vigencia del formato de solicitud", e.formato_solicitud_vigencia),
            ("Formato del soporte de recepción", e.formato_recepcion_codigo),
            ("Versión del formato del soporte de recepción", e.formato_recepcion_version),
            ("Vigencia del formato del soporte de recepción", e.formato_recepcion_vigencia),
            ("Exportado el", timezone.now()),
        ],
    )
    _hoja(
        wb,
        "Unidades",
        ["Código", "Nombre", "Admite decimales", "Activa"],
        Unidad.objects.values_list("codigo", "nombre", "admite_decimales", "activa"),
    )
    _hoja(
        wb,
        "Catálogo",
        ["Código", "Nombre", "Grupo", "Unidad", "Tipo", "Activo"],
        Material.objects.select_related("grupo")
        .order_by("codigo")
        .values_list("codigo", "nombre", "grupo__nombre", "unidad", "tipo", "activo"),
    )
    _hoja(wb, "Clientes", ["Nombre", "NIT", "Archivado"], Cliente.objects.values_list("nombre", "nit", "archivado"))
    _hoja(
        wb,
        "Proyectos",
        ["Nombre", "Número", "Cliente", "Archivado", "Creado"],
        Proyecto.objects.values_list("nombre", "codigo", "cliente__nombre", "archivado", "creado_en"),
    )
    usuarios = get_user_model().objects.filter(is_superuser=False).prefetch_related("groups").order_by("username")
    _hoja(
        wb,
        "Usuarios",
        ["Usuario", "Nombre", "Apellidos", "Perfil", "Activo", "Último ingreso", "Creado"],
        [
            (
                u.username,
                u.first_name,
                u.last_name,
                next((PERFILES[g.name] for g in u.groups.all() if g.name in PERFILES), ""),
                u.is_active,
                u.last_login,
                u.date_joined,
            )
            for u in usuarios
        ],
    )
    # Remisiones (#40–#50; desde el #46 ya no las del prototipo): una fila por remisión y una por elemento de su
    # versión vigente, con lo recibido y la novedad
    remisiones = (
        Remision.objects.exclude(estado=Remision.Estado.EN_PREPARACION)
        .select_related("solicitud", "proyecto", "cliente", "generada_por", "recepcion__receptor")
        .defer("recepcion__pdf_oficial")
        .order_by("generada_en")
    )
    nombre = lambda u: (u.get_full_name() or u.username) if u else ""  # noqa: E731
    _hoja(
        wb,
        "Remisiones",
        [
            "ID",
            "Número",
            "Estado",
            "Solicitud",
            "Proyecto",
            "Cliente",
            "Generada",
            "Generó",
            "Última",
            "Conductor",
            "Despachada",
            "Recibió",
            "Recibida",
            "Con novedades",
            "Anulada",
            "Motivo de anulación",
        ],
        [
            (
                str(r.id),
                formato_remision(r.numero, e),
                r.get_estado_display(),
                r.solicitud.numero,
                r.proyecto.nombre,
                r.cliente.nombre if r.cliente_id else "",
                r.generada_en,
                nombre(r.generada_por),
                r.es_ultima,
                r.conductor,
                r.despachada_en,
                nombre(r.recepcion.receptor) if hasattr(r, "recepcion") else "",
                r.recepcion.recibida_en if hasattr(r, "recepcion") else None,
                r.recepcion.con_novedades if hasattr(r, "recepcion") else None,
                r.anulada_en,
                r.motivo_anulacion,
            )
            for r in remisiones
        ],
    )
    recibido = {x.elemento_id: x for x in RecepcionElemento.objects.all()}
    _hoja(
        wb,
        "Ítems de remisión",
        [
            "ID remisión",
            "Número",
            "Versión",
            "Código",
            "Elemento",
            "Unidad",
            "Enviado",
            "Pendiente",
            "Recibido",
            "Novedad",
            "Observación",
        ],
        [
            (
                str(i.version.remision_id),
                formato_remision(i.version.remision.numero, e),
                i.version.numero,
                i.material.codigo,
                i.material.nombre,
                i.material.unidad,
                float(i.cantidad),
                float(i.pendiente) if i.pendiente is not None else None,
                float(recibido[i.pk].recibido) if i.pk in recibido else None,
                recibido[i.pk].novedad if i.pk in recibido else "",
                i.observacion,
            )
            for i in ElementoRemision.objects.filter(version__vigente=True)
            .exclude(version__remision__estado=Remision.Estado.EN_PREPARACION)
            .select_related("version__remision", "material")
            .defer("version__pdf_oficial", "version__contenido")
            .order_by("version__remision__generada_en", "orden")
        ],
    )
    _hoja(
        wb,
        "Bitácora",
        ["Fecha", "Usuario", "Acción", "Objeto", "Detalle", "IP"],
        [
            (r.fecha, r.usuario_texto, r.get_accion_display(), f"{r.modelo} {r.objeto_texto}".strip(), r.detalle, r.ip)
            for r in Registro.objects.order_by("fecha").iterator()
        ],
    )
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
