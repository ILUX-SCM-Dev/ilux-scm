"""Soporte de recepción en PDF y en Excel (#51, §11.1, D25, RN8, RN9).

- Sale de la **foto de la versión firmada** (`vista(rem, rec.version)`), no del catálogo de hoy ni de la versión
  vigente: si almacén modificó la remisión después, el soporte sigue diciendo lo que se firmó.
- Se arma al recibir, en la misma transacción, y se guarda en la base con su huella (`Recepcion.pdf_oficial`). Nunca
  se sobrescribe. Una recepción anterior al #51 lo arma la primera vez que se pide y lo dice en el documento.
- Sin precios ni existencias: lo enviado, lo recibido, el resultado y la novedad de cada elemento, y la firma.
- El Excel se arma al pedirlo y no se guarda (D25). No lleva la imagen de la firma (un Excel se edita): lleva la huella
  de la firma y la del PDF oficial, que es el documento que vale.
"""

import hashlib
from io import BytesIO

from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.units import mm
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
from remisiones.documentos import _caja, _iso, _num, _origen, vista
from remisiones.services.pdf import (
    AVISO,
    AVISO_FONDO,
    FONDO,
    LINEA,
    ST,
    TINTA,
    _decorar,
    _escape,
    _fecha,
    que_quepa,
)

TITULO = "Soporte de recepción"


def nombre_archivo(rec, extension="pdf"):
    return f"Soporte_recepcion_{rec.remision.numero_texto}_v{rec.version.numero}.{extension}"


def _nombre(u):
    return u.get_full_name() or u.username


def filas_de(rec, d=None):
    """Una fila por elemento de la versión firmada: nombre y unidad de su foto (RN9), lo enviado y lo recibido."""
    from .models import RecepcionElemento

    d = d or vista(rec.remision, rec.version)
    resultados = {x.elemento.material_id: x for x in rec.elementos.select_related("elemento")}
    filas = []
    for e in d["elementos"]:
        x = resultados.get(e["material"])
        filas.append(
            {
                "codigo": e["codigo"],
                "nombre": e["nombre"],
                "unidad": e["unidad"],
                "enviado": e["cantidad"],
                "recibido": "" if x is None else str(x.recibido),
                "resultado": "—"
                if x is None
                else ("Con novedad" if x.resultado == RecepcionElemento.Resultado.NOVEDAD else "Recibido"),
                "novedad": "" if x is None else x.novedad,
            }
        )
    return filas


def generar(rec, despues_de_la_firma=False):
    """PDF del soporte. `despues_de_la_firma`: la recepción es anterior al #51 y el soporte se arma ahora."""
    empresa = Empresa.actual()
    rem = rec.remision
    d = vista(rem, rec.version)
    referencia = f"{TITULO} · Remisión {d['numero_texto']} v{d['version']}"
    buf = BytesIO()
    doc = BaseDocTemplate(
        buf,
        pagesize=LETTER,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=34 * mm,
        bottomMargin=20 * mm,
        title=f"{TITULO} de la remisión {d['numero_texto']} versión {d['version']}",
        author=empresa.nombre,
    )
    ancho = LETTER[0] - 36 * mm
    marco = Frame(
        18 * mm, 20 * mm, ancho, LETTER[1] - 54 * mm, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0
    )
    decorar = _decorar(rem.estado, empresa, titulo=TITULO, documento="recepcion", marca="", referencia=referencia)
    doc.addPageTemplates([PageTemplate(id="soporte", frames=[marco], onPage=decorar)])

    def P(t, s="normal"):
        return Paragraph(_escape(t), ST[s])

    story = []
    titulo = Table(
        [
            [
                Paragraph(f"Remisión No. {_escape(d['numero_texto'])}", ST["titulo"]),
                P(f"Versión firmada: {d['version']}", "etq"),
            ]
        ],
        colWidths=[ancho * 0.7, ancho * 0.3],
    )
    titulo.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "BOTTOM"), ("ALIGN", (1, 0), (1, 0), "RIGHT")]))
    story += [titulo, Spacer(1, 3 * mm)]
    if despues_de_la_firma:
        story += [
            _caja(
                f"<b>Generado el {_escape(_fecha(timezone.now()))}, después de la firma.</b> La recepción es anterior"
                " al soporte automático; los datos son los de la versión firmada y la firma es la que se guardó.",
                AVISO,
                AVISO_FONDO,
                ancho,
            ),
            Spacer(1, 3 * mm),
        ]
    if rec.version_desactualizada:
        story += [
            _caja(
                f"Se firmó la versión {d['version']}, que ya había sido reemplazada por una más nueva cuando llegó"
                " la firma. Este soporte corresponde a la versión firmada.",
                AVISO,
                AVISO_FONDO,
                ancho,
            ),
            Spacer(1, 3 * mm),
        ]
    if _origen(d):
        story += [_caja(_escape(_origen(d)), AVISO, AVISO_FONDO, ancho), Spacer(1, 3 * mm)]

    proyecto = d["proyecto"] or {}
    servicio = " · ".join(x for x in (proyecto.get("codigo"), proyecto.get("nombre")) if x)
    cliente = (d.get("cliente") or {}).get("nombre") or "—"
    firmada = rec.firmada_en_dispositivo or rec.recibida_en
    datos = [
        [P("Remisión generada", "etq"), P("Señor(es)", "etq")],
        [P(_iso(d.get("generada_en")), "valor"), P(cliente, "valor")],
        [P("N.° del proyecto o servicio", "etq"), P("Solicitud", "etq")],
        [P(servicio or "—", "valor"), P(f"{d['solicitud']['numero']} · pidió {d.get('solicitante') or ''}", "valor")],
        [P("Firmada", "etq"), P("Registrada en el sistema", "etq")],
        [P(_fecha(firmada), "valor"), P(_fecha(rec.recibida_en), "valor")],
    ]
    t = Table(datos, colWidths=[ancho * 0.5, ancho * 0.5])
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
    story += [t, Spacer(1, 5 * mm)]

    # Un resultado por elemento de la versión firmada (sin precios)
    filas = [[P(h, "hdr" if h in ("Material", "Und", "Resultado", "Novedad") else "hdrd") for h in _CABECERA]]
    for f in filas_de(rec, d):
        filas.append(
            [
                Paragraph(f"{_escape(f['codigo'])} · {_escape(f['nombre'])}", ST["normal"]),
                P(f["unidad"]),
                Paragraph(f"<b>{_num(f['enviado'])}</b>", ST["der"]),
                Paragraph(_num(f["recibido"]), ST["der"]),
                P(f["resultado"]),
                P(f["novedad"]),
            ]
        )
    tabla = Table(filas, colWidths=[ancho * w for w in (0.34, 0.08, 0.1, 0.1, 0.13, 0.25)], repeatRows=1)
    tabla.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(empresa.color_principal)),
                ("LINEBELOW", (0, 0), (-1, 0), 1.4, TINTA),
                ("LINEBELOW", (0, 1), (-1, -1), 0.5, LINEA),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story += [
        que_quepa(tabla, ancho),
        Spacer(1, 2 * mm),
        P("Enviado: lo que salió en la versión firmada · Recibido: lo que llegó a la obra", "peq"),
        Spacer(1, 4 * mm),
    ]

    img = P("(imagen de la firma no disponible)", "peq")  # recepciones viejas sin archivo al migrar (#156)
    try:
        if rec.imagen_firma is not None:
            png = bytes(rec.imagen_firma.png)
            img = Image(BytesIO(png), width=60 * mm, height=20 * mm, kind="proportional", hAlign="LEFT")
    except Exception:  # noqa: BLE001  (una imagen dañada no impide el documento)
        pass
    firma = [
        P("Recibido por", "etq"),
        img,
        Paragraph(
            f"<b>{_escape(rec.firmante)}</b> · {_escape(_fecha(firmada))}"
            + (" · <b>con novedades</b>" if rec.con_novedades else " · sin novedades"),
            ST["peq"],
        ),
        P(f"Huella de la firma (SHA-256): {rec.firma_sha256}", "peq"),
    ]
    bloque = Table([[firma]], colWidths=[ancho])
    bloque.setStyle(TableStyle([("LINEABOVE", (0, 0), (0, 0), 0.9, TINTA), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    story.append(KeepTogether([Spacer(1, 6 * mm), bloque]))
    doc.build(story)
    return buf.getvalue()


_CABECERA = ("Material", "Und", "Enviado", "Recibido", "Resultado", "Novedad")


def guardar(rec, despues_de_la_firma=False):
    """D25: el soporte se guarda una sola vez y no se sobrescribe. Devuelve True si lo armó ahora."""
    if rec.pdf_sha256:
        return False
    pdf = generar(rec, despues_de_la_firma=despues_de_la_firma)
    rec.pdf_oficial = pdf
    rec.pdf_sha256 = hashlib.sha256(pdf).hexdigest()
    rec.save(update_fields=["pdf_oficial", "pdf_sha256"])
    return True


def generar_excel(rec):
    """Excel del soporte: hoja de datos y hoja de elementos, cada una con su tabla de Excel en la fila 1."""
    from decimal import Decimal

    from openpyxl import Workbook

    from remisiones.services.excel import _bytes, _hoja
    from remisiones.services.pdf import _formato

    rem = rec.remision
    d = vista(rem, rec.version)
    proyecto = d["proyecto"] or {}
    datos = [
        ("Documento", TITULO),
        ("Remisión", d["numero_texto"]),
        ("Versión firmada", d["version"]),
        ("Remisión generada", _iso(d.get("generada_en"))),
        ("Señor(es)", (d.get("cliente") or {}).get("nombre") or "—"),
        ("N.° del proyecto o servicio", " · ".join(x for x in (proyecto.get("codigo"), proyecto.get("nombre")) if x)),
        ("Solicitud", d["solicitud"]["numero"]),
        ("Solicitante", d.get("solicitante") or ""),
        ("Recibido por", rec.firmante),
        ("Firmada", _fecha(rec.firmada_en_dispositivo or rec.recibida_en)),
        ("Registrada en el sistema", _fecha(rec.recibida_en)),
        ("Novedades", "Sí" if rec.con_novedades else "No"),
    ]
    if rec.version_desactualizada:
        datos.append(("Versión desactualizada al firmar", "Sí: ya había una versión más nueva"))
    if _origen(d):
        datos.append(("Origen de los datos", _origen(d)))
    formato = _formato(Empresa.actual(), "recepcion")
    if formato:
        datos.append(("Formato", formato))
    datos += [
        ("Huella de la firma (SHA-256)", rec.firma_sha256),
        ("Huella del PDF del soporte (SHA-256)", rec.pdf_sha256 or "—"),
    ]
    wb = Workbook()
    wb.remove(wb.active)
    _hoja(wb, "Soporte", "Soporte", ["Dato", "Valor"], datos)
    filas = [
        [
            f["codigo"],
            f["nombre"],
            f["unidad"],
            Decimal(f["enviado"]),
            Decimal(f["recibido"]) if f["recibido"] else None,
            f["resultado"],
            f["novedad"],
        ]
        for f in filas_de(rec, d)
    ]
    _hoja(
        wb,
        "Elementos",
        "Elementos",
        ["Código", "Material", "Und", "Enviado", "Recibido", "Resultado", "Novedad"],
        filas,
        anchos={"Material": 36, "Novedad": 40},
    )
    return _bytes(wb)
