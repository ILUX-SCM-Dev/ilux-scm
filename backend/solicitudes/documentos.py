"""PDF y Excel de una solicitud (#37, §11). Se generan cuando se piden y no se guardan (D25).

El encabezado, los colores, el logo y el formato (código, versión y vigencia) salen de la configuración de la
empresa (#63, D20), con el mismo diseño del PDF de la remisión. La imagen de las firmas de autorización solo va en
el documento de quien puede verlas (líder, director, administrador; D1); para los demás sale quién firmó y cuándo.
"""

from io import BytesIO

from openpyxl import Workbook
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    Image,
    KeepTogether,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from configuracion.models import Empresa
from remisiones.services.excel import _bytes, _hoja
from remisiones.services.pdf import (
    AVISO,
    AVISO_FONDO,
    FONDO,
    LINEA,
    MAL,
    MAL_FONDO,
    OK,
    OK_FONDO,
    ST,
    TINTA,
    F,
    _decorar,
    _escape,
    _estilo,
    _fecha,
    _fmt_cantidad,
)

from .models import Solicitud

E = Solicitud.Estado
TIPOS = [
    ("tipo_material", "Material"),
    ("tipo_herramientas", "Herramientas"),
    ("tipo_equipo_seguridad", "Equipo de seguridad"),
    ("tipo_cotizacion", "Cotización"),
]
VERDES = {E.AUTORIZADA, E.EN_PROCESO_DESPACHO, E.REMISIONADA}


def _nombre(u):
    return (u.get_full_name() or u.username) if u else ""


def _si_no(v):
    return "Sí" if v else "No"


def _num(v):
    return "—" if v is None else _fmt_cantidad(v)


def _dia(d):
    return d.strftime("%d/%m/%Y") if d else "—"


def datos_generales(sol):
    """Pares (dato, valor) que comparten el PDF y el Excel."""
    return [
        ("Proyecto", sol.proyecto.nombre if sol.proyecto_id else "—"),
        ("Cliente", sol.cliente.nombre if sol.cliente_id else "—"),
        ("Solicitante", _nombre(sol.solicitante)),
        ("Fecha requerida", _dia(sol.fecha_requerida)),
        ("Enviada", _fecha(sol.enviada_en)),
        ("Número de servicio", str(sol.numero_servicio) if sol.numero_servicio else "—"),
        ("Cotización interna", sol.numero_cotizacion_interna or "—"),
        ("Tipo", ", ".join(t for k, t in TIPOS if getattr(sol, k)) or "—"),
    ]


def datos_operativos(sol):
    return [
        ("Técnicos", _num(sol.tecnicos)),
        ("Auxiliares", _num(sol.auxiliares)),
        ("Horas", _num(sol.horas)),
        ("Días", _num(sol.dias)),
        ("Horario", sol.get_horario_display() if sol.horario else "—"),
        ("Vehículo de la empresa", _si_no(sol.vehiculo_empresa)),
        ("Viáticos", _si_no(sol.viaticos)),
    ]


def _elementos(sol):
    return list(sol.elementos.select_related("material").order_by("orden", "id"))


def _autorizaciones(sol):
    return list(sol.autorizaciones.select_related("usuario").order_by("fecha", "id"))


def _aprobacion(sol):
    return getattr(sol, "aprobacion_cliente", None)


def nombre_archivo(sol, extension):
    return f"Solicitud_{sol.numero}.{extension}"


# ---------------------------------------------------------------- PDF


def _chip(sol):
    fg, bg = (
        (OK, OK_FONDO)
        if sol.estado in VERDES
        else (MAL, MAL_FONDO)
        if sol.estado == E.CANCELADA
        else (AVISO, AVISO_FONDO)
    )
    texto = sol.get_estado_display()
    p = Paragraph(_escape(texto), _estilo("chipsol", fontName=F["neg"], fontSize=10, leading=12, textColor=fg))
    chip = Table([[p]], colWidths=[pdfmetrics.stringWidth(texto, F["neg"], 10) + 20], hAlign="RIGHT")
    chip.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), bg),
                ("ROUNDEDCORNERS", [4, 4, 4, 4]),
                ("LEFTPADDING", (0, 0), (-1, -1), 9),
                ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return chip


def _bloque_datos(pares, ancho):
    """Datos en dos columnas sobre fondo gris: etiqueta arriba, valor abajo."""
    filas = []
    for i in range(0, len(pares), 2):
        par = pares[i : i + 2] + ([("", "")] if len(pares[i : i + 2]) == 1 else [])
        filas.append([Paragraph(_escape(t), ST["etq"]) for t, _ in par])
        filas.append([Paragraph(_escape(v), ST["valor"]) for _, v in par])
    t = Table(filas, colWidths=[ancho * 0.5, ancho * 0.5])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), FONDO),
                ("BOX", (0, 0), (-1, -1), 0.6, LINEA),
                ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                ("TOPPADDING", (0, 0), (-1, 0), 7),
                ("BOTTOMPADDING", (0, -1), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    return t


def _aviso(texto, fg, bg, ancho):
    t = Table([[Paragraph(texto, _estilo("aviso" + str(id(texto)), textColor=fg))]], colWidths=[ancho])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), bg),
                ("ROUNDEDCORNERS", [4, 4, 4, 4]),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    return t


def _imagen_firma(aut):
    try:
        with aut.imagen.open("rb") as f:
            return Image(BytesIO(f.read()), width=60 * mm, height=20 * mm, kind="proportional", hAlign="LEFT")
    except Exception:  # noqa: BLE001  (un archivo que falta no impide el documento)
        return Paragraph("(imagen de la firma no disponible)", ST["peq"])


def generar_pdf(sol, ver_firmas):
    empresa = Empresa.actual()
    buf = BytesIO()
    doc = BaseDocTemplate(
        buf,
        pagesize=LETTER,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=34 * mm,
        bottomMargin=20 * mm,
        title=f"Solicitud {sol.numero}",
        author=empresa.nombre,
    )
    ancho = LETTER[0] - 36 * mm
    marco = Frame(
        18 * mm, 20 * mm, ancho, LETTER[1] - 54 * mm, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0
    )
    decorar = _decorar(
        sol.estado,
        empresa,
        titulo="Solicitud de materiales y servicio",
        documento="solicitud",
        marca="CANCELADA" if sol.estado == E.CANCELADA else "",
    )
    doc.addPageTemplates([PageTemplate(id="solicitud", frames=[marco], onPage=decorar)])

    def P(t, s="normal"):
        return Paragraph(_escape(t), ST[s])

    story = []
    cab = Table(
        [[Paragraph(f"Solicitud No. {_escape(sol.numero)}", ST["titulo"]), _chip(sol)]],
        colWidths=[ancho * 0.62, ancho * 0.38],
    )
    cab.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (0, 0), 0),
                ("RIGHTPADDING", (1, 0), (1, 0), 0),
            ]
        )
    )
    story += [cab, Spacer(1, 4 * mm), _bloque_datos(datos_generales(sol), ancho), Spacer(1, 6 * mm)]

    if sol.estado == E.CANCELADA:
        story += [
            _aviso(f"<b>Solicitud cancelada.</b> Motivo: {_escape(sol.motivo_cancelacion)}", MAL, MAL_FONDO, ancho),
            Spacer(1, 5 * mm),
        ]

    # Elementos
    filas = [[P("#", "hdr"), P("Código", "hdr"), P("Elemento", "hdr"), P("Unidad", "hdr"), P("Cantidad", "hdrd")]]
    elementos = _elementos(sol)
    for i, e in enumerate(elementos, 1):
        desc = _escape(e.material.nombre)
        if e.observacion:
            desc += f'<br/><font size="7.5" color="#66645F">{_escape(e.observacion)}</font>'
        filas.append(
            [
                P(str(i)),
                P(e.material.codigo),
                Paragraph(desc, ST["normal"]),
                P(e.material.unidad_nombre),
                Paragraph(f"<b>{_fmt_cantidad(e.cantidad)}</b>", ST["der"]),
            ]
        )
    if not elementos:
        filas.append(["", "", P("Sin elementos"), "", ""])
    tabla = Table(filas, colWidths=[ancho * 0.06, ancho * 0.16, ancho * 0.52, ancho * 0.12, ancho * 0.14], repeatRows=1)
    tabla.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(empresa.color_principal)),
                ("LINEBELOW", (0, 0), (-1, 0), 1.4, TINTA),
                ("LINEBELOW", (0, 1), (-1, -1), 0.5, LINEA),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story += [P("Elementos solicitados", "etq"), Spacer(1, 1.5 * mm), tabla, Spacer(1, 2 * mm)]
    story += [P(f"Total de ítems: {len(elementos)}", "peq"), Spacer(1, 5 * mm)]

    actividades = [a.descripcion for a in sol.actividades.order_by("orden", "id")]
    if actividades:
        story.append(P("Actividades", "etq"))
        story += [P(f"{i}. {a}") for i, a in enumerate(actividades, 1)]
        story.append(Spacer(1, 4 * mm))
    if sol.observaciones:
        story += [
            P("Observaciones", "etq"),
            Paragraph(_escape(sol.observaciones).replace("\n", "<br/>"), ST["normal"]),
            Spacer(1, 4 * mm),
        ]

    story += [
        P("Información operativa del servicio", "etq"),
        Spacer(1, 1.5 * mm),
        _bloque_datos(datos_operativos(sol), ancho),
        Spacer(1, 6 * mm),
    ]

    aprobacion = _aprobacion(sol)
    if aprobacion:
        texto = (
            f"<b>Cotización aprobada por el cliente</b>, marcada por {_escape(_nombre(aprobacion.marcada_por))} "
            f"el {_fecha(aprobacion.fecha)}"
        )
        if aprobacion.nota:
            texto += f". Nota: {_escape(aprobacion.nota)}"
        story += [_aviso(texto, OK, OK_FONDO, ancho), Spacer(1, 5 * mm)]

    # Firmas de autorización (D1: la imagen solo para quien puede verla)
    bloque = [P("Autorización", "etq"), Spacer(1, 2 * mm)]
    auts = _autorizaciones(sol)
    if auts:
        celdas = []
        for a in auts:
            pie = Paragraph(
                f"<b>{_escape(_nombre(a.usuario))}</b><br/>{_escape(a.get_tipo_display())}<br/>"
                f"Firmó el {_fecha(a.fecha)}",
                ST["peq"],
            )
            # Imagen (o espacio) sobre la línea; debajo, quién firmó
            celda = Table([[_imagen_firma(a) if ver_firmas else Spacer(1, 6 * mm)], [pie]], colWidths=[ancho * 0.44])
            celda.setStyle(
                TableStyle(
                    [
                        ("LINEABOVE", (0, 1), (0, 1), 0.9, TINTA),
                        ("LEFTPADDING", (0, 0), (-1, -1), 0),
                        ("ALIGN", (0, 0), (0, 0), "LEFT"),
                        ("TOPPADDING", (0, 1), (0, 1), 3),
                    ]
                )
            )
            celdas.append(celda)
        celdas = celdas[:2] + [""] * (2 - len(celdas[:2]))
        firmas = Table([celdas], colWidths=[ancho * 0.5, ancho * 0.5])
        firmas.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 18),
                ]
            )
        )
        bloque.append(firmas)
        if not ver_firmas:
            bloque += [Spacer(1, 1.5 * mm), P("La imagen de la firma la ven la líder y el director.", "peq")]
    else:
        bloque.append(P("Sin firma de autorización todavía.", "peq"))
    bloque += [Spacer(1, 3 * mm), P(f"ID: {sol.id}", "peq")]
    story.append(KeepTogether(bloque))

    doc.build(story)
    return buf.getvalue()


# ---------------------------------------------------------------- Excel


def generar_excel(sol):
    """Dos hojas con tabla de Excel en la fila 1 (como los demás Excel): los datos y los elementos."""
    datos = [("Número", sol.numero), ("Estado", sol.get_estado_display())]
    datos += datos_generales(sol)
    datos += datos_operativos(sol)
    actividades = [a.descripcion for a in sol.actividades.order_by("orden", "id")]
    datos += [(f"Actividad {i}", a) for i, a in enumerate(actividades, 1)]
    datos.append(("Observaciones", sol.observaciones or "—"))
    aprobacion = _aprobacion(sol)
    if aprobacion:
        datos.append(("Aprobación del cliente", f"{_nombre(aprobacion.marcada_por)} · {_fecha(aprobacion.fecha)}"))
    for a in _autorizaciones(sol):
        datos.append(("Autorizada por", f"{_nombre(a.usuario)} ({a.get_tipo_display()}) · {_fecha(a.fecha)}"))
    if sol.estado == E.CANCELADA:
        datos.append(("Motivo de cancelación", sol.motivo_cancelacion))

    wb = Workbook()
    wb.remove(wb.active)
    _hoja(wb, "Solicitud", "Solicitud", ["Dato", "Valor"], datos, anchos={"Dato": 26, "Valor": 60})
    filas = [
        [i, e.material.codigo, e.material.nombre, e.material.unidad_nombre, float(e.cantidad), e.observacion]
        for i, e in enumerate(_elementos(sol), 1)
    ]
    _hoja(
        wb,
        "Elementos",
        "Elementos",
        ["#", "Código", "Elemento", "Unidad", "Cantidad", "Observación"],
        filas,
        anchos={"Elemento": 48, "Observación": 30},
    )
    return _bytes(wb)
