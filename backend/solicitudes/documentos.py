"""PDF y Excel de una solicitud (#37, §11). Se generan cuando se piden y no se guardan (D25).

El encabezado, los colores, el logo y el formato (código, versión y vigencia) salen de la configuración de la
empresa (#63, D20), con el mismo diseño del PDF de la remisión. La imagen de las firmas de autorización solo va en
el documento de quien puede verlas (líder, director, administrador; D1); para los demás sale quién firmó y cuándo.
"""

import re
from datetime import date
from decimal import Decimal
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
    que_quepa,
)

from .models import Solicitud
from .servicios import contenido_comercial

E = Solicitud.Estado
TIPOS = [
    ("tipo_material", "Material"),
    ("tipo_herramientas", "Herramientas"),
    ("tipo_equipo_seguridad", "Equipo de seguridad"),
    ("tipo_cotizacion", "Cotización"),
]
SERVICIO = "Número de servicio"
VERDES = {E.AUTORIZADA, E.EN_PROCESO_DESPACHO, E.REMISIONADA}


def _nombre(u):
    return (u.get_full_name() or u.username) if u else ""


def _si_no(v):
    return "Sí" if v else "No"


def _num(v):
    return "—" if v is None else _fmt_cantidad(v)


def _dia(d):
    return d.strftime("%d/%m/%Y") if d else "—"


def vista(sol):
    """Datos comerciales del documento (AUD-16).

    Firmada: lo que se firmó (Autorizacion.contenido), con los nombres del catálogo y del proyecto de ese momento.
    Sin firma, o firmada antes de que existiera esa foto: los datos actuales, y el documento lo dice.
    """
    firmada = next((a for a in _autorizaciones(sol) if a.contenido), None)
    if firmada:
        return {**firmada.contenido, "fuente": "firmada", "version_firmada": firmada.version_firmada}
    fuente = "actual_firma_antigua" if sol.autorizaciones.exists() else "actual"
    return {**contenido_comercial(sol), "fuente": fuente}


def _decimal(v):
    return None if v is None else Decimal(str(v))


def _con_miles(texto):
    """Como en la app (AUD-143): «1200» se ve «1.200»; «COT-045» y «0045» quedan igual."""
    return f"{int(texto):,}".replace(",", ".") if re.fullmatch(r"[1-9][0-9]*", texto or "") else texto


def datos_generales(sol, v):
    """Pares (dato, valor) que comparten el PDF y el Excel."""
    return [
        ("Proyecto", v["proyecto"]["nombre"] if v["proyecto"] else "—"),
        ("Cliente", v["cliente"]["nombre"] if v["cliente"] else "—"),
        ("Solicitante", v["solicitante"]),
        ("Fecha requerida", _dia(date.fromisoformat(v["fecha_requerida"]) if v["fecha_requerida"] else None)),
        ("Enviada", _fecha(sol.enviada_en)),
        (SERVICIO, v["numero_servicio"] or "—"),  # el número va sin formato: cada documento le pone los puntos
        ("Cotización interna", _con_miles(v["numero_cotizacion_interna"]) or "—"),
        ("Tipo", ", ".join(t for k, t in TIPOS if v["tipos"].get(k)) or "—"),
    ]


def datos_operativos(v):
    horario = dict(Solicitud.Horario.choices).get(v["horario"]) if v["horario"] else None
    return [
        ("Técnicos", _num(v["tecnicos"])),
        ("Auxiliares", _num(v["auxiliares"])),
        ("Horas", _num(_decimal(v["horas"]))),
        ("Días", _num(v["dias"])),
        ("Horario", horario or "—"),
        ("Vehículo de la empresa", _si_no(v["vehiculo_empresa"])),
        ("Viáticos", _si_no(v["viaticos"])),
    ]


def origen(sol, v):
    """Una línea que dice de dónde salen los datos del documento (AUD-16)."""
    if v["fuente"] == "firmada":
        return "Datos como estaban al momento de la firma."
    if v["fuente"] == "actual_firma_antigua":
        return (
            "Firmada antes de guardar el contenido firmado: el documento usa los datos actuales del catálogo "
            "y del proyecto."
        )
    if sol.estado == E.CANCELADA:
        return "Se canceló sin firma de autorización: el documento usa los datos actuales del catálogo y del proyecto."
    return "Aún sin firma de autorización: el documento usa los datos actuales y puede cambiar."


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


def _valor(dato, valor):
    # El número de servicio va como en la app: con puntos de miles, en rojo y negrita (AUD-116)
    if dato == SERVICIO and valor != "—":
        return Paragraph(f'<font name="{F["neg"]}" color="{MAL.hexval()}">{_fmt_cantidad(valor)}</font>', ST["valor"])
    return Paragraph(_escape(valor), ST["valor"])


# Cuántas columnas ocupa cada dato, fila por fila; todas las filas suman lo mismo. Los nombres largos llevan más ancho
# y así una solicitud corta cabe en una hoja (AUD-116)
ANCHOS_GENERALES = [(2, 2), (1, 1, 1, 1), (1, 3)]
ANCHOS_OPERATIVOS = [(1, 1, 1, 1, 1, 2, 1)]


def _bloque_datos(pares, anchos, ancho):
    """Datos sobre fondo gris: etiqueta arriba, valor abajo."""
    filas, uniones, pendientes = [], [], list(pares)
    for fila in anchos:
        etiquetas, valores = [], []
        for columnas in fila:
            dato, valor = pendientes.pop(0)
            if columnas > 1:
                desde, hasta = len(etiquetas), len(etiquetas) + columnas - 1
                uniones += [("SPAN", (desde, n), (hasta, n)) for n in (len(filas), len(filas) + 1)]
            etiquetas += [Paragraph(_escape(dato), ST["etq"])] + [""] * (columnas - 1)
            valores += [_valor(dato, valor)] + [""] * (columnas - 1)
        filas += [etiquetas, valores]
    t = Table(filas, colWidths=[ancho / sum(anchos[0])] * sum(anchos[0]))
    t.setStyle(
        TableStyle(
            [
                *uniones,
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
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
    return que_quepa(t, ancho)


def _imagen_firma(aut):
    # La imagen está en la base (#156); falta solo en firmas viejas cuyo archivo no estaba al migrarlas
    try:
        if aut.imagen_firma is not None:
            png = bytes(aut.imagen_firma.png)
            return Image(BytesIO(png), width=60 * mm, height=20 * mm, kind="proportional", hAlign="LEFT")
    except Exception:  # noqa: BLE001  (una imagen dañada no impide el documento)
        pass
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
        referencia=f"Solicitud {sol.numero}",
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
    v = vista(sol)
    story += [cab, Spacer(1, 1.5 * mm), P(origen(sol, v), "peq"), Spacer(1, 3 * mm)]
    story += [_bloque_datos(datos_generales(sol, v), ANCHOS_GENERALES, ancho), Spacer(1, 4 * mm)]

    if sol.estado == E.CANCELADA:
        story += [
            _aviso(f"<b>Solicitud cancelada.</b> Motivo: {_escape(sol.motivo_cancelacion)}", MAL, MAL_FONDO, ancho),
            Spacer(1, 5 * mm),
        ]

    # Elementos
    filas = [[P("#", "hdr"), P("Código", "hdr"), P("Elemento", "hdr"), P("Unidad", "hdr"), P("Cantidad", "hdrd")]]
    elementos = v["elementos"]
    for i, e in enumerate(elementos, 1):
        desc = _escape(e["nombre"])
        if e["observacion"]:
            desc += f'<br/><font size="7.5" color="#66645F">{_escape(e["observacion"])}</font>'
        filas.append(
            [
                P(str(i)),
                P(e["codigo"]),
                Paragraph(desc, ST["normal"]),
                P(e["unidad_nombre"]),
                Paragraph(f"<b>{_fmt_cantidad(Decimal(e['cantidad']))}</b>", ST["der"]),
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
    story += [P("Elementos solicitados", "etq"), Spacer(1, 1.5 * mm), que_quepa(tabla, ancho), Spacer(1, 2 * mm)]
    story += [P(f"Total de ítems: {len(elementos)}", "peq"), Spacer(1, 3 * mm)]

    actividades = v["actividades"]
    if actividades:
        story.append(P("Actividades", "etq"))
        story += [P(f"{i}. {a}") for i, a in enumerate(actividades, 1)]
        story.append(Spacer(1, 4 * mm))
    if v["observaciones"]:
        story += [
            P("Observaciones", "etq"),
            Paragraph(_escape(v["observaciones"]).replace("\n", "<br/>"), ST["normal"]),
            Spacer(1, 4 * mm),
        ]

    # AUD-24: el título y el recuadro van juntos; no se parten entre dos páginas
    story += [
        KeepTogether(
            [
                P("Información operativa del servicio", "etq"),
                Spacer(1, 1.5 * mm),
                _bloque_datos(datos_operativos(v), ANCHOS_OPERATIVOS, ancho),
            ]
        ),
        Spacer(1, 4 * mm),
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
    if auts and not ver_firmas:
        # Sin línea ni espacio vacío: parecía que faltaba firmar (AUD-116)
        for a in auts:
            texto = (
                f"<b>Autorizada con firma en el SCM</b> por {_escape(a.firmante)}, {_escape(a.get_tipo_display())}, "
                f"el {_fecha(a.fecha)}."
            )
            bloque += [_aviso(texto, OK, OK_FONDO, ancho), Spacer(1, 1.5 * mm)]
        bloque.append(
            P(
                "La imagen de la firma no sale en esta copia: solo la ven la líder, el director y el administrador.",
                "peq",
            )
        )
    elif auts:
        celdas = []
        for a in auts:
            pie = Paragraph(
                f"<b>{_escape(a.firmante)}</b><br/>{_escape(a.get_tipo_display())}<br/>Firmó el {_fecha(a.fecha)}",
                ST["peq"],
            )
            # Imagen sobre la línea; debajo, quién firmó
            celda = Table([[_imagen_firma(a)], [pie]], colWidths=[ancho * 0.44])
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
    else:
        cancelada = sol.estado == E.CANCELADA
        bloque.append(P("Se canceló antes de firmarse." if cancelada else "Sin firma de autorización todavía.", "peq"))
    bloque += [Spacer(1, 3 * mm), P(f"ID: {sol.id}", "peq")]
    story.append(KeepTogether(bloque))

    doc.build(story)
    return buf.getvalue()


# ---------------------------------------------------------------- Excel


def generar_excel(sol):
    """Dos hojas con tabla de Excel en la fila 1 (como los demás Excel): los datos y los elementos."""
    v = vista(sol)
    datos = [("Número", sol.numero), ("Estado", sol.get_estado_display()), ("Origen de los datos", origen(sol, v))]
    datos += datos_generales(sol, v)
    datos += datos_operativos(v)
    datos += [(f"Actividad {i}", a) for i, a in enumerate(v["actividades"], 1)]
    datos.append(("Observaciones", v["observaciones"] or "—"))
    aprobacion = _aprobacion(sol)
    if aprobacion:
        datos.append(("Aprobación del cliente", f"{_nombre(aprobacion.marcada_por)} · {_fecha(aprobacion.fecha)}"))
    for a in _autorizaciones(sol):
        datos.append(("Autorizada por", f"{a.firmante} ({a.get_tipo_display()}) · {_fecha(a.fecha)}"))
    if sol.estado == E.CANCELADA:
        datos.append(("Motivo de cancelación", sol.motivo_cancelacion))

    wb = Workbook()
    wb.remove(wb.active)
    _hoja(wb, "Solicitud", "Solicitud", ["Dato", "Valor"], datos, anchos={"Dato": 26, "Valor": 60})
    filas = [
        [i, e["codigo"], e["nombre"], e["unidad_nombre"], Decimal(e["cantidad"]), e["observacion"]]
        for i, e in enumerate(v["elementos"], 1)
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
