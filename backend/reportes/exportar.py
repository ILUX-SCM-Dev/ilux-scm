"""Exportación completa de los datos en un Excel (#67, D19): la empresa saca su información sin llamar al equipo.

Una hoja por tipo de dato. Nunca incluye contraseñas ni imágenes de firmas (solo quién firmó y cuándo).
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
from remisiones.models import ItemRemisionPrototipo, RemisionPrototipo
from reportes.excel_seguro import agregar_fila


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
    wb.properties.creator = e.nombre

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
    remisiones = RemisionPrototipo.objects.select_related(
        "proyecto", "recibida_por", "entregada_por", "firma"
    ).order_by("creada_en")
    _hoja(
        wb,
        "Remisiones",
        ["ID", "Número", "Estado", "Proyecto", "Entregó", "Recibió", "Firmó", "Creada", "Firmada", "Anulada", "Motivo"],
        [
            (
                str(r.id),
                formato_remision(r.numero, e),
                r.get_estado_display(),
                r.proyecto.nombre,
                r.entregada_por.get_username(),
                r.recibida_por.nombre,
                getattr(getattr(r, "firma", None), "nombre", ""),
                r.creada_en,
                r.firmada_en,
                r.anulada_en,
                r.motivo_anulacion,
            )
            for r in remisiones
        ],
    )
    _hoja(
        wb,
        "Ítems de remisión",
        ["ID remisión", "Número", "Código", "Elemento", "Cantidad", "Unidad", "Observación"],
        [
            (
                str(i.remision_id),
                formato_remision(i.remision.numero, e),
                i.material.codigo,
                i.material.nombre,
                float(i.cantidad),
                i.material.unidad,
                i.observacion,
            )
            for i in ItemRemisionPrototipo.objects.select_related("remision", "material").order_by(
                "remision__creada_en"
            )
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
