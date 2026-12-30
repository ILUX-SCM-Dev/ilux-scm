"""Exportación a Excel (openpyxl) con el nombre y el color de la empresa de la configuración (#63).

Las hojas llevan una Tabla de Excel con nombre fijo y el encabezado en la fila 1, para que Power Automate
pueda usar 'List rows present in a table'. Por eso el diseño no agrega filas encima de la tabla.
"""

from copy import copy
from io import BytesIO

from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.properties import PageSetupProperties
from openpyxl.worksheet.table import Table, TableStyleInfo

from configuracion.models import Empresa
from reportes.excel_seguro import agregar_fila, texto_excel

FUENTE = "Calibri"
TINTA = "1C1B1B"
ROJO = "A11D13"
LINEA = Side(style="thin", color="DDDCD7")
BASE = Border(bottom=LINEA)
CABECERA = Border(bottom=Side(style="medium", color=TINTA))
# Estados con texto y color (el color nunca va solo): (color de letra, fondo)
ESTADOS = {
    "Firmada": ("176B42", "E2F3E9"),
    "Borrador": ("7A5200", "FFF1C2"),
    "Anulada": ("A11D13", "FBE6E3"),
    "Sí": ("A11D13", "FBE6E3"),
}
# Columnas de cifras: alineadas a la derecha
SERVICIO = "Número de servicio"  # como en la app: con puntos de miles, en rojo y negrita (AUD-116)
NUMEROS = {"Cantidad", "Ítems", "Horas sin firmar", "Días de retraso"}


def _local(dt):
    return timezone.localtime(dt).replace(tzinfo=None) if dt else None


def _dar_estilo(c, enc, estado, formato):
    c.font = Font(name=FUENTE, size=10.5, color=TINTA)
    c.border = BASE
    c.alignment = Alignment(vertical="center", horizontal="right" if enc in NUMEROS else "left", indent=1)
    if estado:
        letra, fondo = ESTADOS[estado]
        c.font = Font(name=FUENTE, size=10.5, bold=True, color=letra)
        c.fill = PatternFill("solid", fgColor=fondo)
        c.alignment = Alignment(vertical="center", horizontal="center")
    if formato:
        c.number_format = formato
    if enc == SERVICIO:
        c.font = Font(name=FUENTE, size=10.5, bold=True, color=ROJO)
        c.number_format = "#,##0"  # Excel pone el separador del idioma del computador


def _hoja(wb, titulo, nombre_tabla, encabezados, filas, anchos=None, formatos=None):
    empresa = Empresa.actual()
    relleno = PatternFill("solid", fgColor=empresa.color_principal.lstrip("#"))
    ws = wb.create_sheet(titulo)
    agregar_fila(ws, encabezados)
    for f in filas:
        agregar_fila(ws, f)  # texto literal, nunca fórmula (AUD-04)
    for c in ws[1]:
        c.font = Font(name=FUENTE, bold=True, size=11, color="000000")
        c.fill = relleno
        c.border = CABECERA
        c.alignment = Alignment(
            vertical="center", horizontal="right" if c.value in NUMEROS else "left", indent=1, wrap_text=True
        )
    ws.row_dimensions[1].height = 28
    # Armar el estilo de cada celda es lo más lento de un libro grande (AUD-57): se arma una vez por columna y se copia
    estilos, contenido = {}, [0] * len(encabezados)
    for fila in ws.iter_rows(min_row=2):
        ws.row_dimensions[fila[0].row].height = 20
        for i, c in enumerate(fila):
            # En las hojas «Dato / Valor», el dato lo dice la primera celda de la fila
            enc = SERVICIO if i == 1 and fila[0].value == SERVICIO else encabezados[i]
            estado = c.value if enc in ("Estado", "Vencida") and c.value in ESTADOS else None
            clave = (enc, estado, c.number_format)  # openpyxl ya les puso el suyo a las fechas
            if clave in estilos:
                c._style = copy(estilos[clave])
            else:
                _dar_estilo(c, enc, estado, (formatos or {}).get(enc))
                estilos[clave] = c._style
            if c.value is not None:
                contenido[i] = max(contenido[i], len(str(c.value)))
    for i, h in enumerate(encabezados):
        # ancho = el mayor entre el indicado, el del encabezado y el del contenido más largo (tope 60)
        ws.column_dimensions[get_column_letter(i + 1)].width = min(
            max((anchos or {}).get(h, 0), len(str(h)) + 4, contenido[i] + 4, 12), 60
        )
    ws.freeze_panes = "A2"
    ws.sheet_properties.tabColor = "F3B600"
    ws.sheet_view.showGridLines = False
    ws.sheet_view.zoomScale = 100
    # Impresión: horizontal, a lo ancho de una hoja, con el encabezado repetido y el nombre de la empresa al pie
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    ws.print_title_rows = "1:1"
    ws.page_margins.left = ws.page_margins.right = 0.4
    ws.oddFooter.left.text = texto_excel(f"{empresa.nombre} · Sistema de Control de Materiales")
    ws.oddFooter.right.text = "Página &P de &N"
    for lado in (ws.oddFooter.left, ws.oddFooter.right):
        lado.size = 8
        lado.font = f"{FUENTE},Regular"
    if ws.max_row >= 2:  # una tabla de Excel necesita al menos una fila de datos
        tabla = Table(displayName=nombre_tabla, ref=f"A1:{get_column_letter(len(encabezados))}{ws.max_row}")
        tabla.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=False)
        ws.add_table(tabla)
    return ws


def excel_herramientas(items):
    enc = [
        "Código",
        "Herramienta / equipo",
        "Tipo",
        "Cantidad",
        "Remisión",
        "Proyecto",
        "Recibido por",
        "Entregada el",
        "Devolver antes de",
        "Días de retraso",
        "Vencida",
    ]
    hoy = timezone.localdate()
    filas = []
    for it in items:
        r = it.remision
        retraso = (hoy - it.devolver_antes_de).days if it.devolver_antes_de and it.devolver_antes_de < hoy else 0
        filas.append(
            [
                it.material.codigo,
                it.material.nombre,
                it.material.get_tipo_display(),
                float(it.cantidad),
                r.numero_formato,
                r.proyecto.nombre,
                r.recibida_por.nombre,
                _local(r.firmada_en),
                it.devolver_antes_de,
                retraso,
                "Sí" if retraso else "No",
            ]
        )
    wb = Workbook()
    wb.remove(wb.active)
    _hoja(
        wb,
        "Herramientas entregadas",
        "HerramientasEntregadas",
        enc,
        filas,
        anchos={"Herramienta / equipo": 44, "Proyecto": 32, "Recibido por": 24, "Entregada el": 18},
        formatos={"Entregada el": "dd/mm/yyyy hh:mm", "Devolver antes de": "dd/mm/yyyy"},
    )
    return _bytes(wb)


def _bytes(wb):
    wb.properties.creator = texto_excel(Empresa.actual().nombre)
    wb.properties.title = "Sistema de Control de Materiales (SCM)"
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
