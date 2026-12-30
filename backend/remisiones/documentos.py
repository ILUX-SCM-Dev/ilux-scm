"""PDF y Excel de la remisión nueva (#45, §11.1) sobre el formato OP-I-F-01 de la configuración (D10, D20).

- Los datos comerciales salen de la foto de cada versión (`VersionRemision.contenido`, AUD-36), nunca del catálogo
  de hoy. Una versión generada antes de la foto se arma con los datos actuales y el documento lo dice.
- Tabla Cant · Und · Material · E · R · P · D: lo pedido en la solicitud, la unidad, el elemento, lo enviado, lo
  recibido (vacío hasta la recepción del #48), lo pendiente (columna P de esa versión) y la devolución (vacía hasta
  la fase 2). Sin valor unitario ni total.
- **PDF oficial** de cada versión: se arma al generarla o modificarla, se guarda en la base con su huella y nunca se
  sobrescribe (D25). Lleva solo lo emitido.
- **PDF de consulta**: se arma cuando se pide, con lo que ha pasado después (conductor, no entrega, anulación,
  recepción cuando exista). No se guarda.
- QR: un identificador firmado que solo abre la remisión con sesión iniciada (no muestra nada sin ella).
"""

import hashlib
from decimal import Decimal
from io import BytesIO

from django.conf import settings
from django.core import signing
from openpyxl import Workbook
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

from catalogo.nombres import nombrar_foto
from configuracion.consecutivos import formato_remision
from configuracion.models import Empresa

from .models import Remision
from .services.excel import _bytes, _hoja
from .services.pdf import (
    AVISO,
    AVISO_FONDO,
    FONDO,
    LINEA,
    MAL,
    MAL_FONDO,
    ST,
    TINTA,
    _decorar,
    _escape,
    _estilo,
    _fecha,
    _fmt_cantidad,
    _qr,
    que_quepa,
)

R = Remision.Estado
SAL_QR = "remisiones.qr"


# ---------------------------------------------------------------- QR


def token_qr(rem):
    """Identificador firmado de la remisión: `<uuid>:<firma>`. No dice el número ni nada de su contenido y no se
    puede inventar. Es siempre el mismo para una remisión (#48): sin señal, el celular lo reconoce por el uuid entre
    las remisiones que tiene descargadas, y el servidor comprueba la firma al sincronizar."""
    return signing.Signer(salt=SAL_QR).sign(str(rem.pk))


# Quien lo lee está en la obra: qué hoja buscar y dónde está el código (AUD-115). El QR va al final de `generar_pdf`
QR_NO_ES_REMISION = (
    "Ese código no es de una remisión. Busca la hoja que dice «Remisión de materiales», la que trae el conductor: "
    "el código QR está al final, abajo a la derecha."
)


def remision_de_token(token):
    """El id de la remisión del token, o None si el token no es válido."""
    try:
        return signing.Signer(salt=SAL_QR).unsign(token or "")
    except signing.BadSignature:
        return None


def url_qr(rem, request=None):
    base = settings.URL_PUBLICA.rstrip("/") + "/" if settings.URL_PUBLICA else None
    if base is None:
        base = request.build_absolute_uri("/") if request is not None else "/"
    return f"{base}r/{token_qr(rem)}"


# ---------------------------------------------------------------- Datos


def _pedidos(rem):
    """Lo pedido por material en la solicitud (para versiones sin `pedido` en su foto)."""
    total = {}
    for e in rem.solicitud.elementos.all():
        total[e.material_id] = total.get(e.material_id, Decimal("0")) + e.cantidad
    return total


def _elementos(v):
    """Las filas de una versión sin foto. Quien arma muchas (el consolidado) las trae antes, en `filas` (AUD-56)."""
    return v.filas if hasattr(v, "filas") else v.elementos.select_related("material").order_by("orden", "id")


def vista(rem, version=None, empresa=None):
    """Lo que dice una versión (por defecto la vigente): de su foto o, si no la tiene, de los datos de hoy."""
    v = version or rem.versiones.defer("pdf_oficial").get(vigente=True)
    foto = v.contenido
    if foto:
        datos = dict(foto, origen="generada")
    else:
        sol = rem.solicitud
        datos = {
            "numero_texto": formato_remision(rem.numero, empresa),
            "version": v.numero,
            "motivo": v.motivo,
            "version_creada_en": v.creada_en.isoformat() if v.creada_en else None,
            "solicitud": {"numero": sol.numero},
            "solicitante": sol.solicitante.get_full_name() or sol.solicitante.username,
            "proyecto": {"codigo": getattr(rem.proyecto, "codigo", ""), "nombre": rem.proyecto.nombre},
            "cliente": {"nombre": rem.cliente.nombre} if rem.cliente_id else None,
            "generada_en": rem.generada_en.isoformat() if rem.generada_en else None,
            "generada_por": (rem.generada_por.get_full_name() or rem.generada_por.username) if rem.generada_por else "",
            "elementos": [
                {
                    "material": e.material_id,
                    "codigo": e.material.codigo,
                    "nombre": e.material.nombre,
                    "unidad": e.material.unidad,
                    "cantidad": str(e.cantidad),
                    "pendiente": None if e.pendiente is None else str(e.pendiente),
                    "observacion": e.observacion,
                }
                for e in _elementos(v)
            ],
            "origen": "actual",
        }
    pedidos = None
    for e in datos["elementos"]:
        if "pedido" not in e:
            pedidos = pedidos if pedidos is not None else _pedidos(rem)
            e["pedido"] = str(pedidos.get(e["material"], Decimal("0")))
    datos["vigente"] = v.vigente
    return datos


def _iso(t):
    from django.utils.dateparse import parse_datetime

    return _fecha(parse_datetime(t)) if t else "—"


def _num(v):
    return "" if v in (None, "") else _fmt_cantidad(Decimal(v))


def _origen(d):
    if d["origen"] == "actual":
        return "Generada antes de que se guardara la foto de cada versión: se muestran los datos actuales."
    return ""


def nombre_archivo(rem, extension, version=None):
    v = f"_v{version}" if version else ""
    return f"Remision_{rem.numero_texto}{v}.{extension}"


# ---------------------------------------------------------------- PDF


def _caja(texto, fg, bg, ancho):
    t = Table([[Paragraph(texto, _estilo("caja" + str(id(texto)), textColor=fg))]], colWidths=[ancho])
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


def generar_pdf(rem, version=None, oficial=False, request=None):
    """PDF de una versión. `oficial`: solo lo emitido (sin despacho, novedades ni anulación); se guarda aparte."""
    empresa = Empresa.actual()
    d = vista(rem, version)
    buf = BytesIO()
    doc = BaseDocTemplate(
        buf,
        pagesize=LETTER,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=34 * mm,
        bottomMargin=20 * mm,
        title=f"Remisión {d['numero_texto']} versión {d['version']}",
        author=empresa.nombre,
    )
    ancho = LETTER[0] - 36 * mm
    marco = Frame(
        18 * mm, 20 * mm, ancho, LETTER[1] - 54 * mm, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0
    )
    anulada = not oficial and rem.estado == R.ANULADA
    sustituida = not d["vigente"]
    marca = "ANULADA" if anulada else ("SUSTITUIDA" if sustituida and not oficial else "")
    decorar = _decorar(rem.estado, empresa, marca=marca, referencia=f"Remisión {d['numero_texto']} v{d['version']}")
    doc.addPageTemplates([PageTemplate(id="remision", frames=[marco], onPage=decorar)])

    def P(t, s="normal"):
        return Paragraph(_escape(t), ST[s])

    story = []
    titulo = Table(
        [
            [
                Paragraph(f"Remisión No. {_escape(d['numero_texto'])}", ST["titulo"]),
                P(f"Versión {d['version']}" + (" · oficial" if oficial else " · consulta"), "etq"),
            ]
        ],
        colWidths=[ancho * 0.7, ancho * 0.3],
    )
    titulo.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "BOTTOM"), ("ALIGN", (1, 0), (1, 0), "RIGHT")]))
    story += [titulo, Spacer(1, 3 * mm)]
    if d["version"] > 1:
        story += [
            _caja(
                f"<b>Versión {d['version']}</b>, modificada el {_escape(_iso(d.get('version_creada_en')))}"
                f" por {_escape(d.get('version_creada_por') or '')}. Motivo: {_escape(d.get('motivo') or '')}",
                AVISO,
                AVISO_FONDO,
                ancho,
            ),
            Spacer(1, 3 * mm),
        ]
    if sustituida and not oficial:
        story += [
            _caja("Esta versión fue reemplazada por una más nueva: no es la vigente.", MAL, MAL_FONDO, ancho),
            Spacer(1, 3 * mm),
        ]
    if _origen(d):
        story += [_caja(_escape(_origen(d)), AVISO, AVISO_FONDO, ancho), Spacer(1, 3 * mm)]

    proyecto = d["proyecto"] or {}
    servicio = " · ".join(x for x in (proyecto.get("codigo"), proyecto.get("nombre")) if x)
    cliente = (d.get("cliente") or {}).get("nombre") or "—"
    datos = [
        [P("Fecha", "etq"), P("Señor(es)", "etq")],
        [P(_iso(d.get("generada_en")), "valor"), P(cliente, "valor")],
        [P("N.° del proyecto o servicio", "etq"), P("Solicitud", "etq")],
        [P(servicio or "—", "valor"), P(f"{d['solicitud']['numero']} · pidió {d.get('solicitante') or ''}", "valor")],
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

    # Tabla del formato: Cant · Und · Material · E · R · P · D (sin precios)
    filas = [
        [
            P(h, "hdrd" if h not in ("Und", "Material") else "hdr")
            for h in ("Cant", "Und", "Material", "E", "R", "P", "D")
        ]
    ]
    observaciones = []
    nombres = nombrar_foto(d["elementos"])  # en las observaciones, por su nombre (AUD-112)
    from recepcion.servicios import aviso_otra_version, firmo_la_version  # recepcion importa remisiones

    rec = getattr(rem, "recepcion", None) if not oficial else None
    mostrada = version or rem.vigente
    firmo = firmo_la_version(rec, mostrada)  # RN8: la firma solo vale para la versión firmada (#157)
    recibidos = {}
    if firmo:
        for x in rec.elementos.select_related("elemento"):
            recibidos[x.elemento.material_id] = x
    for e in d["elementos"]:
        nombre = Paragraph(
            f"{_escape(e['codigo'])} · {_escape(e['nombre'])}"
            + (
                f'<br/><font size="7.5" color="#66645F">{_escape(e["observacion"])}</font>'
                if e.get("observacion")
                else ""
            ),
            ST["normal"],
        )
        filas.append(
            [
                Paragraph(_num(e.get("pedido")), ST["der"]),
                P(e["unidad"]),
                nombre,
                Paragraph(f"<b>{_num(e['cantidad'])}</b>", ST["der"]),
                Paragraph(_num(recibidos[e["material"]].recibido) if e["material"] in recibidos else "", ST["der"]),
                Paragraph(_num(e.get("pendiente")), ST["der"]),
                Paragraph("", ST["der"]),  # D: devolución (fase 2)
            ]
        )
        if e.get("observacion"):
            observaciones.append(f"{nombres[e['material']]}: {e['observacion']}")
        x = recibidos.get(e["material"])
        if x is not None and x.novedad:
            observaciones.append(f"Novedad en {nombres[e['material']]}: {x.novedad}")
    tabla = Table(
        filas,
        colWidths=[ancho * w for w in (0.1, 0.09, 0.45, 0.09, 0.09, 0.09, 0.09)],
        repeatRows=1,
    )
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
        P("E: enviado · R: recibido · P: pendiente después de esta remisión · D: devolución", "peq"),
        Spacer(1, 4 * mm),
    ]

    # Observaciones, entregado por, conductor y recepción
    entregado = d.get("generada_por") or "—"
    conductor = "—"
    if not oficial and rem.conductor:
        conductor = rem.conductor
        if rem.despachada_por_id:
            entregado = rem.despachada_por.get_full_name() or rem.despachada_por.username
    # AUD-130: una observación o novedad por renglón, a lo ancho. Si son muchas siguen en la hoja siguiente
    if observaciones:
        primera, *resto = [P(o) for o in observaciones]
        story += [KeepTogether([P("Observaciones", "etq"), primera]), *resto, Spacer(1, 3 * mm)]
        pie = [
            [P("Entregado por", "etq"), P("Conductor", "etq")],
            [P(entregado, "valor"), P(conductor, "valor")],
        ]
        columnas = [ancho * 0.5, ancho * 0.5]
    else:
        pie = [
            [P("Observaciones", "etq"), P("Entregado por", "etq"), P("Conductor", "etq")],
            [P("—"), P(entregado, "valor"), P(conductor, "valor")],
        ]
        columnas = [ancho * 0.5, ancho * 0.25, ancho * 0.25]
    tp = Table(pie, colWidths=columnas)
    tp.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    story += [KeepTogether([tp]), Spacer(1, 4 * mm)]  # los títulos no se separan de sus nombres

    if not oficial and rem.estado == R.PENDIENTE_ENTREGA:
        story += [
            _caja(
                f"<b>No llegó a la obra</b> (marcado el {_escape(_fecha(rem.no_entregada_en))}). "
                f"Motivo: {_escape(rem.motivo_no_entrega)}",
                MAL,
                MAL_FONDO,
                ancho,
            ),
            Spacer(1, 3 * mm),
        ]
    if anulada:
        quien = (rem.anulada_por.get_full_name() or rem.anulada_por.username) if rem.anulada_por_id else ""
        story += [
            _caja(
                f"<b>Remisión anulada</b> el {_escape(_fecha(rem.anulada_en))} por {_escape(quien)}. "
                f"Motivo: {_escape(rem.motivo_anulacion)}",
                MAL,
                MAL_FONDO,
                ancho,
            ),
            Spacer(1, 3 * mm),
        ]

    if rec is not None and not firmo:
        recepcion = [
            P("Recibido por", "etq"),
            Spacer(1, 4 * mm),
            Paragraph(f"<b>{_escape(aviso_otra_version(rec, mostrada))}</b>", ST["peq"]),
        ]
    elif rec is not None:
        img = P("(imagen de la firma no disponible)", "peq")  # recepciones viejas sin archivo al migrar (#156)
        try:
            if rec.imagen_firma is not None:
                png = bytes(rec.imagen_firma.png)
                img = Image(BytesIO(png), width=55 * mm, height=18 * mm, kind="proportional", hAlign="LEFT")
        except Exception:  # noqa: BLE001  (una imagen dañada no impide el documento)
            pass
        recepcion = [
            P("Recibido por", "etq"),
            img,
            Paragraph(
                f"<b>{_escape(rec.firmante)}</b> · {_escape(_fecha(rec.firmada_en_dispositivo or rec.recibida_en))}"
                + (" · <b>con novedades</b>" if rec.con_novedades else " · sin novedades")
                + (f" · firmó la versión {rec.version.numero}" if rec.version_desactualizada else ""),
                ST["peq"],
            ),
        ]
    else:
        recepcion = [
            P("Recibido por", "etq"),
            Spacer(1, 14 * mm),
            P(
                "Está anulada: no se recibe."
                if anulada
                else "Pendiente de recepción: la firma, las novedades y la fecha se registran al escanear el QR.",
                "peq",
            ),
        ]
    qr = [_qr(url_qr(rem, request)), P("Escanee con su sesión iniciada en el SCM", "peq")]
    firma = Table([[recepcion, qr]], colWidths=[ancho * 0.7, ancho * 0.3])
    firma.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
                ("LINEABOVE", (0, 0), (0, 0), 0.9, TINTA),
                ("LEFTPADDING", (0, 0), (0, 0), 0),
                ("RIGHTPADDING", (0, 0), (0, 0), 20),
            ]
        )
    )
    story.append(KeepTogether([Spacer(1, 6 * mm), firma]))
    doc.build(story)
    return buf.getvalue()


def guardar_oficial(rem, version, request=None):
    """D25: el PDF oficial de una versión se guarda una sola vez y no se sobrescribe."""
    if version.pdf_sha256:
        return
    pdf = generar_pdf(rem, version, oficial=True, request=request)
    version.pdf_oficial = pdf
    version.pdf_sha256 = hashlib.sha256(pdf).hexdigest()
    version.save(update_fields=["pdf_oficial", "pdf_sha256"])


# ---------------------------------------------------------------- Excel


def generar_excel(rem, version=None):
    """Excel individual: hoja de datos y hoja de elementos, cada una con tabla de Excel en la fila 1."""
    d = vista(rem, version)
    proyecto = d["proyecto"] or {}
    datos = [
        ("Remisión", d["numero_texto"]),
        ("Versión", d["version"]),
        ("Estado", rem.get_estado_display()),
        ("Fecha", _iso(d.get("generada_en"))),
        ("Señor(es)", (d.get("cliente") or {}).get("nombre") or "—"),
        ("N.° del proyecto o servicio", " · ".join(x for x in (proyecto.get("codigo"), proyecto.get("nombre")) if x)),
        ("Solicitud", d["solicitud"]["numero"]),
        ("Solicitante", d.get("solicitante") or ""),
        ("Entregado por", d.get("generada_por") or ""),
        ("Conductor", rem.conductor or "—"),
    ]
    if d["version"] > 1:
        datos.append(("Motivo de la versión", d.get("motivo") or ""))
    if rem.estado == R.PENDIENTE_ENTREGA:
        datos.append(("No llegó a la obra", rem.motivo_no_entrega))
    if rem.estado == R.ANULADA:
        datos.append(("Motivo de anulación", rem.motivo_anulacion))
    if _origen(d):
        datos.append(("Origen de los datos", _origen(d)))
    from recepcion.servicios import aviso_otra_version, firmo_la_version  # recepcion importa remisiones

    rec = getattr(rem, "recepcion", None)
    mostrada = version or rem.vigente
    recibidos_excel = {}
    if rec is not None and not firmo_la_version(rec, mostrada):
        datos.append(("Recepción", aviso_otra_version(rec, mostrada)))  # RN8 (#157)
    elif rec is not None:
        nombres = nombrar_foto(d["elementos"])
        recibidos_excel = {x.elemento.material_id: x.recibido for x in rec.elementos.select_related("elemento")}
        datos.append(("Recibido por", f"{rec.firmante} · {_fecha(rec.firmada_en_dispositivo or rec.recibida_en)}"))
        datos += [
            (f"Novedad en {nombres.get(x.elemento.material_id, x.elemento.material.nombre)}", x.novedad)
            for x in rec.elementos.select_related("elemento__material")
            if x.novedad
        ]
    wb = Workbook()
    wb.remove(wb.active)
    _hoja(wb, "Remision", "Remision", ["Dato", "Valor"], datos)
    filas = [
        [
            Decimal(e["pedido"]) if e.get("pedido") else None,
            e["unidad"],
            e["codigo"],
            e["nombre"],
            Decimal(e["cantidad"]),
            recibidos_excel.get(e["material"]),
            Decimal(e["pendiente"]) if e.get("pendiente") is not None else None,
            None,
            e.get("observacion") or "",
        ]
        for e in d["elementos"]
    ]
    _hoja(
        wb,
        "Elementos",
        "Elementos",
        ["Cant", "Und", "Código", "Material", "E", "R", "P", "D", "Observación"],
        filas,
    )
    return _bytes(wb)
