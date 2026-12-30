"""PDF de la remisión (ReportLab) con la identidad de la empresa: nombre, logo, color y datos del formato salen de
la configuración (#63, D10, D20). Tipografía Barlow.

Solo cambia la presentación: los datos, el QR de verificación y la firma son los mismos de siempre.
Si las fuentes no se pueden cargar, usa Helvetica y el documento se genera igual.
"""

from io import BytesIO
from pathlib import Path

from django.utils import timezone
from PIL import Image as Imagen
from reportlab.graphics import renderPDF  # noqa: F401  (necesario para el widget QR)
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, Paragraph

ASSETS = Path(__file__).resolve().parent / "assets"

# Paleta de la aplicación. El color principal de la empresa se toma de la configuración en cada PDF
TINTA = colors.HexColor("#1C1B1B")
TINTA_3 = colors.HexColor("#66645F")  # texto secundario (5,3:1 sobre blanco)
LINEA = colors.HexColor("#DDDCD7")
FONDO = colors.HexColor("#F3F3F0")
OK, OK_FONDO = colors.HexColor("#176B42"), colors.HexColor("#E2F3E9")
MAL, MAL_FONDO = colors.HexColor("#A11D13"), colors.HexColor("#FBE6E3")
AVISO, AVISO_FONDO = colors.HexColor("#7A5200"), colors.HexColor("#FFF1C2")


def _registrar_fuentes():
    """Barlow (texto) y Barlow Semi Condensed (títulos y cifras). Devuelve los nombres a usar."""
    try:
        for nombre, archivo in (
            ("Barlow", "Barlow-Regular.ttf"),
            ("Barlow-SemiBold", "Barlow-SemiBold.ttf"),
            ("Barlow-Bold", "Barlow-Bold.ttf"),
            ("BarlowSC-Bold", "BarlowSemiCondensed-Bold.ttf"),
        ):
            pdfmetrics.registerFont(TTFont(nombre, str(ASSETS / "fonts" / archivo)))
        pdfmetrics.registerFontFamily(
            "Barlow", normal="Barlow", bold="Barlow-Bold", italic="Barlow", boldItalic="Barlow-Bold"
        )
        return {"txt": "Barlow", "semi": "Barlow-SemiBold", "neg": "Barlow-Bold", "tit": "BarlowSC-Bold"}
    except Exception:  # noqa: BLE001 - sin fuentes, el PDF sigue funcionando con Helvetica
        return {"txt": "Helvetica", "semi": "Helvetica-Bold", "neg": "Helvetica-Bold", "tit": "Helvetica-Bold"}


F = _registrar_fuentes()
_GLIFOS = getattr(getattr(pdfmetrics.getFont(F["txt"]), "face", None), "charToGlyph", None)

_base = getSampleStyleSheet()


def _estilo(nombre, **kw):
    kw.setdefault("fontName", F["txt"])
    kw.setdefault("fontSize", 9.5)
    kw.setdefault("leading", 12.5)
    kw.setdefault("textColor", TINTA)
    return ParagraphStyle(nombre, parent=_base["Normal"], **kw)


ST = {
    "normal": _estilo("n"),
    "peq": _estilo("p", fontSize=8, leading=10.5, textColor=TINTA_3),
    "etq": _estilo("e", fontName=F["semi"], fontSize=8, leading=10.5, textColor=TINTA_3),
    "titulo": _estilo("t", fontName=F["tit"], fontSize=24, leading=26),
    "hdr": _estilo("h", fontName=F["neg"], fontSize=8.5, leading=11, textColor=colors.black),
    "hdrd": _estilo("hd", fontName=F["neg"], fontSize=8.5, leading=11, textColor=colors.black, alignment=TA_RIGHT),
    "der": _estilo("d", alignment=TA_RIGHT),
    "valor": _estilo("v", fontSize=10.5, leading=13.5),
}


def _fmt_cantidad(valor):
    s = f"{valor:,.2f}".rstrip("0").rstrip(".")
    return s.replace(",", "X").replace(".", ",").replace("X", ".")  # 1.250,5


def _fecha(dt):
    return timezone.localtime(dt).strftime("%d/%m/%Y %H:%M") if dt else "—"


def _escape(t):
    t = (t or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    if _GLIFOS:  # un carácter que la fuente no tiene se vería como un recuadro
        t = "".join(c if (ord(c) in _GLIFOS or c in "\n\t") else "?" for c in t)
    return t


def _formato(empresa, documento="remision"):
    """Línea del formato oficial (D10): "Código OP-I-F-01 · Versión 03 · Vigencia 23/09/2023", solo lo que exista.

    `documento`: "remision", "solicitud" (#37) o "recepcion" (#51); cada uno tiene su código, versión y vigencia
    en la configuración.
    """
    codigo = getattr(empresa, f"formato_{documento}_codigo")
    version = getattr(empresa, f"formato_{documento}_version")
    vigencia = getattr(empresa, f"formato_{documento}_vigencia")
    partes = []
    if codigo:
        partes.append(f"Código {codigo}")
    if version:
        partes.append(f"Versión {version}")
    if vigencia:
        partes.append(f"Vigencia {vigencia:%d/%m/%Y}")
    return " · ".join(partes)


def imagen_firma(guardada, ancho, alto):
    """La firma para el documento, o un texto si no está o está dañada (AUD-130). ReportLab abre la imagen después, al
    armar el PDF, cuando ya no hay quien ataje el error: por eso se abre completa aquí."""
    try:
        if guardada is not None:
            png = bytes(guardada.png)
            Imagen.open(BytesIO(png)).load()
            return Image(BytesIO(png), width=ancho, height=alto, kind="proportional", hAlign="LEFT")
    except Exception:  # noqa: BLE001  (una imagen dañada no impide el documento)
        pass
    # También las firmas viejas cuyo archivo no estaba al pasarlas a la base (#156)
    return Paragraph("(imagen de la firma no disponible)", ST["peq"])


def _logo(empresa):
    """ImageReader del logo configurado, o None."""
    if not empresa.logo:
        return None
    try:
        Imagen.open(BytesIO(bytes(empresa.logo))).load()
        return ImageReader(BytesIO(bytes(empresa.logo)))
    except Exception:  # noqa: BLE001  (un logo dañado no debe impedir el PDF)
        return None


# Lo que mide el espacio entre el encabezado y el pie de cada hoja, en los tres documentos
ALTO_HOJA = LETTER[1] - 54 * mm


def que_quepa(tabla, ancho):
    """AUD-130: una fila más alta que la hoja entera tumbaba el documento. Solo en ese caso se deja partir; las demás
    filas pasan completas a la hoja siguiente."""
    tabla.wrap(ancho, ALTO_HOJA)
    if max(tabla._rowHeights) > ALTO_HOJA:
        tabla.splitInRow = 1
    return tabla


# Marca de agua por estado de la remisión
MARCAS = {"ANULADA": "ANULADA", "BORRADOR": "BORRADOR"}


def _decorar(estado, empresa, titulo="Remisión de materiales", documento="remision", marca=None, referencia=""):
    """Encabezado (logo y banda del color de la empresa), pie y marca de agua.

    La solicitud (#37) usa el mismo encabezado con su título, su formato y su marca ("CANCELADA"). `referencia`:
    de qué documento es cada hoja, junto al número de página (regla 9 de CLAUDE.md, AUD-75).
    """
    principal = colors.HexColor(empresa.color_principal)
    logo = _logo(empresa)
    formato = _formato(empresa, documento)
    marca = marca if marca is not None else MARCAS.get(estado)
    pie = " · ".join(x for x in (empresa.nombre, empresa.nit and f"NIT {empresa.nit}", empresa.telefono) if x)

    def dibujar(canvas, doc):
        canvas.saveState()
        ancho, alto = LETTER
        # Encabezado: logo (o el nombre de la empresa) a la izquierda, nombre del documento a la derecha y banda
        dibujado = False
        if logo is not None:
            iw, ih = logo.getSize()
            lh = 12 * mm
            lw = min(52 * mm, lh * iw / ih)
            lh = lw * ih / iw
            try:
                canvas.drawImage(logo, 18 * mm, alto - 8 * mm - lh, width=lw, height=lh, mask="auto")
                dibujado = True
            except Exception:  # noqa: BLE001
                pass
        if not dibujado:
            canvas.setFillColor(TINTA)
            canvas.setFont(F["tit"], 16)
            canvas.drawString(18 * mm, alto - 17 * mm, empresa.nombre[:40])
        canvas.setFillColor(TINTA)
        canvas.setFont(F["tit"], 14)
        canvas.drawRightString(ancho - 18 * mm, alto - 13.5 * mm, titulo)
        canvas.setFillColor(TINTA_3)
        canvas.setFont(F["txt"], 8.5)
        canvas.drawRightString(ancho - 18 * mm, alto - 18.5 * mm, formato or "Sistema de Control de Materiales (SCM)")
        canvas.setFillColor(principal)
        canvas.rect(0, alto - 27 * mm, ancho, 3.5 * mm, stroke=0, fill=1)
        # Pie
        canvas.setStrokeColor(LINEA)
        canvas.setLineWidth(0.6)
        canvas.line(18 * mm, 14 * mm, ancho - 18 * mm, 14 * mm)
        canvas.setFillColor(TINTA_3)
        canvas.setFont(F["txt"], 7.5)
        canvas.drawString(18 * mm, 9.5 * mm, f"{pie} · Generado el {_fecha(timezone.now())}")
        canvas.drawRightString(
            ancho - 18 * mm, 9.5 * mm, f"{referencia} · Página {doc.page}" if referencia else f"Página {doc.page}"
        )
        # Marca de agua
        if marca:
            canvas.translate(ancho / 2, alto / 2)
            canvas.rotate(35)
            canvas.setFillColor(
                colors.Color(0.4, 0.39, 0.37, alpha=0.13)
                if marca == "BORRADOR"
                else colors.Color(0.63, 0.11, 0.07, alpha=0.12)
            )
            canvas.setFont(F["neg"], 96 if len(marca) <= 8 else 80)
            canvas.drawCentredString(0, 0, marca)
        canvas.restoreState()

    return dibujar


def _qr(url, lado=26 * mm):
    w = QrCodeWidget(url)
    x0, y0, x1, y1 = w.getBounds()
    d = Drawing(lado, lado, transform=[lado / (x1 - x0), 0, 0, lado / (y1 - y0), 0, 0])
    d.add(w)
    return d
