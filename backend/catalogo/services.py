"""Importación del catálogo desde Excel/CSV (upsert por código).

Se usa tanto desde el comando `importar_catalogo` como desde la API (pantalla de administración).
"""

from io import StringIO
from pathlib import Path

import pandas as pd
from django.db import transaction

from config.entrada import sin_invisibles
from configuracion.models import unidades

from .models import Grupo, Material

# Encabezados aceptados → campo. Sirven el formato genérico (codigo, nombre, grupo, unidad, tipo) y el que exporta el
# sistema contable del primer cliente (sc_detalle_articulo, ...). Cualquier otra columna se ignora.
COLUMNAS = {
    "codigo": "codigo",
    "nombre": "nombre",
    "grupo": "grupo",
    "unidad": "unidad",
    "tipo": "tipo",
    "k_sc_codigo_articulo": "codigo",
    "sc_detalle_articulo": "nombre",
    "sc_detalle_grupo": "grupo",
    "sc_tipo_unidad": "unidad",
}
REQUERIDAS = ("codigo", "nombre", "grupo", "unidad")
MAX_ERRORES = 200
MAX_MUESTRA = 50
# Lo que cabe en la base: sin esto, una fila larga pasaba la vista previa y fallaba con 500 al aplicar
LARGOS = [
    ("codigo", "El código", Material._meta.get_field("codigo").max_length),
    ("nombre", "El nombre", Material._meta.get_field("nombre").max_length),
    ("grupo", "El grupo", Grupo._meta.get_field("nombre").max_length),
]

# Grupos con el mismo significado y distinto nombre en el Excel
ALIAS_GRUPOS = {"MARCACIONES": "MARCACION"}
GRUPO_VACIO = "VARIOS"

# Borrador conservador: solo se asigna tipo por grupo cuando el grupo es claro.
# La base definitiva de Jorge debería traer una columna "tipo" (MATERIAL/HERRAMIENTA/EQUIPO).
GRUPOS_HERRAMIENTA = {"HERRAMIENTA MANO", "BROCAS"}
GRUPOS_EQUIPO = {"ACONDICIONADORES UPS Y REGULAD"}


class ErrorImportacion(ValueError):
    def __init__(self, mensaje, codigo="importacion"):
        super().__init__(mensaje)
        self.codigo = codigo


NO_EXIGIR = object()  # el comando de consola no pide confirmar el archivado (lo corre el administrador a mano)


def tipo_por_grupo(grupo):
    if grupo in GRUPOS_HERRAMIENTA:
        return Material.Tipo.HERRAMIENTA
    if grupo in GRUPOS_EQUIPO:
        return Material.Tipo.EQUIPO
    return Material.Tipo.MATERIAL


def _texto_csv(origen):
    """CSV como texto: UTF-8 (con o sin BOM, como lo guarda Excel) o, si no, Latin-1."""
    if hasattr(origen, "read"):
        crudo = origen.read()
    else:
        crudo = Path(origen).read_bytes()
    if isinstance(crudo, str):
        return StringIO(crudo)
    try:
        return StringIO(crudo.decode("utf-8-sig"))
    except UnicodeDecodeError:
        return StringIO(crudo.decode("latin-1"))


def leer_archivo(origen, nombre=None):
    """origen: ruta (str/Path) o archivo abierto. nombre: nombre original (para saber la extensión)."""
    ext = Path(nombre or str(origen)).suffix.lower()
    try:
        if ext == ".xls":
            df = pd.read_excel(origen, engine="xlrd", dtype=str)
        elif ext in (".xlsx", ".xlsm"):
            df = pd.read_excel(origen, engine="openpyxl", dtype=str)
        elif ext == ".csv":
            df = pd.read_csv(_texto_csv(origen), dtype=str, sep=None, engine="python")  # coma o punto y coma
        else:
            raise ErrorImportacion(f"Formato no soportado: {ext or 'desconocido'} (usa .xls, .xlsx o .csv)")
    except ErrorImportacion:
        raise
    except Exception as exc:  # archivo corrupto, hoja vacía, etc.
        raise ErrorImportacion(f"No se pudo leer el archivo: {exc}") from exc
    df.columns = [str(c).strip().lower() for c in df.columns]
    cols = {}
    for original, campo in COLUMNAS.items():
        if original in df.columns and campo not in cols.values():
            cols[original] = campo
    faltan = [c for c in REQUERIDAS if c not in cols.values()]
    if faltan:
        raise ErrorImportacion(
            f"Faltan columnas: {', '.join(faltan)}. "
            "Usa los encabezados codigo, nombre, grupo, unidad y (opcional) tipo."
        )
    df = df[list(cols)].rename(columns=cols)
    for c in df.columns:
        df[c] = df[c].fillna("").astype(str).map(sin_invisibles).str.strip()
    # Filas totalmente en blanco (las deja Excel al borrar contenido): se ignoran. El índice conserva la fila real
    df = df[(df != "").any(axis=1)]
    for c in ("unidad", "nombre", "grupo"):  # el nombre y el grupo, como al crear un elemento a mano (AUD-137)
        df[c] = df[c].str.upper()
    df["grupo"] = df["grupo"].replace("", GRUPO_VACIO).replace(ALIAS_GRUPOS)
    if "tipo" in df.columns:
        df["tipo"] = df["tipo"].str.upper()
    return df


def grupos_guardados():
    """{nombre en mayúscula: Grupo}. Un grupo guardado como «Cables» es el mismo «CABLES» del archivo: no se crea otro
    al lado (AUD-137). Si ya están los dos, gana el que está en mayúscula."""
    grupos = {}
    for g in Grupo.objects.all():
        clave = g.nombre.strip().upper()
        if clave not in grupos or g.nombre == clave:
            grupos[clave] = g
    return grupos


def analizar(df, desactivar_faltantes=False):
    """Compara el archivo con el catálogo sin cambiar nada. Devuelve el resumen, los errores por fila (con el número
    de fila de Excel) y una muestra de los cambios: es la vista previa del importador (#67)."""
    validas = {c for c, u in unidades().items() if u["activa"]}
    existentes = {m.codigo: m for m in Material.objects.select_related("grupo")}
    grupos = grupos_guardados()
    errores, muestra = [], []
    cuenta = {"nuevos": 0, "actualizados": 0, "sin_cambios": 0}
    duplicados = set(df.codigo[df.codigo.duplicated(keep=False) & (df.codigo != "")])
    filas_ok = []
    for i, fila in zip(df.index + 2, df.itertuples(index=False), strict=True):  # fila 1 = encabezados
        motivo = None
        if not fila.codigo or not fila.nombre:
            motivo = "Falta el código o el nombre."
        elif fila.codigo in duplicados:
            motivo = "Código repetido en el archivo."
        elif fila.unidad not in validas:
            motivo = (
                f"Unidad desconocida: {fila.unidad or '(vacía)'}. Se crean en Gestión › Unidades. "
                "Si no ves esa pestaña, pídesela al administrador."
            )
        elif getattr(fila, "tipo", "") and fila.tipo not in Material.Tipo.values:
            motivo = f"Tipo desconocido: {fila.tipo} (MATERIAL, HERRAMIENTA o EQUIPO)."
        else:
            motivo = next((f"{q} tiene más de {n} letras." for c, q, n in LARGOS if len(getattr(fila, c)) > n), None)
        if motivo:
            errores.append({"fila": int(i), "codigo": fila.codigo, "motivo": motivo})
            continue
        filas_ok.append(fila)
        grupo = grupos[fila.grupo].nombre if fila.grupo in grupos else fila.grupo
        m = existentes.get(fila.codigo)
        if m is None:
            cuenta["nuevos"] += 1
            accion, cambios = "nuevo", {}
        else:
            cambios = {}
            for campo, nuevo, actual in (
                ("nombre", fila.nombre, m.nombre),
                ("grupo", grupo, m.grupo.nombre),
                ("unidad", fila.unidad, m.unidad),
                ("tipo", getattr(fila, "tipo", "") or m.tipo, m.tipo),
                ("activo", True, m.activo),
            ):
                if nuevo != actual:
                    cambios[campo] = [actual, nuevo]
            accion = "actualizado" if cambios else "sin_cambios"
            cuenta["actualizados" if cambios else "sin_cambios"] += 1
        if accion != "sin_cambios" and len(muestra) < MAX_MUESTRA:
            muestra.append({"codigo": fila.codigo, "nombre": fila.nombre, "accion": accion, "cambios": cambios})
    a_archivar = 0
    if desactivar_faltantes:
        en_archivo = set(df.codigo)
        a_archivar = sum(1 for c, m in existentes.items() if m.activo and c not in en_archivo)
    # Un grupo mal escrito no es un error, pero crea otro: por eso la vista previa los nombra
    grupos_nuevos = sorted({f.grupo for f in filas_ok} - set(grupos))
    return {
        "resumen": {**cuenta, "a_archivar": a_archivar, "errores": len(errores), "filas": len(df)},
        "errores": errores[:MAX_ERRORES],
        "grupos_nuevos": grupos_nuevos,
        "muestra": muestra,
        "_filas": filas_ok,
    }


@transaction.atomic
def importar(origen, nombre=None, desactivar_faltantes=False, vista_previa=False, confirmar_archivar=NO_EXIGIR):
    """Con vista_previa solo analiza. Sin ella aplica, pero solo si el archivo no tiene errores: o entra todo bien
    o no entra nada (así no queda un catálogo a medias).

    AUD-03: un archivo sin registros se rechaza siempre (si no, "archivar los que faltan" archivaría todo). Para
    archivar, quien aplica confirma el número que mostró la vista previa; si la base cambió entretanto, no coincide
    y se pide revisar de nuevo. No hay un umbral inventado: cualquier archivado se confirma."""
    df = leer_archivo(origen, nombre)
    if df.empty:
        raise ErrorImportacion(
            "El archivo no trae ningún elemento (solo encabezados o filas en blanco). No se cambió nada.",
            codigo="archivo_vacio",
        )
    analisis = analizar(df, desactivar_faltantes)
    filas = analisis.pop("_filas")
    if vista_previa:
        return analisis
    if errores := analisis["resumen"]["errores"]:
        raise ErrorImportacion(
            f"El archivo tiene {errores} {'fila' if errores == 1 else 'filas'} con error. "
            "Revisa la vista previa y corrige el archivo."
        )
    a_archivar = analisis["resumen"]["a_archivar"]
    if desactivar_faltantes and a_archivar and confirmar_archivar is not NO_EXIGIR:
        try:
            confirmado = int(confirmar_archivar)
        except (TypeError, ValueError):
            confirmado = None
        if confirmado != a_archivar:
            raise ErrorImportacion(
                f"Se archivarían {a_archivar} {'elemento' if a_archivar == 1 else 'elementos'} que no vienen en el "
                "archivo. Revisa la vista previa y confirma ese número para aplicar.",
                codigo="confirmar_archivado",
            )
    existentes = {m.codigo: m for m in Material.objects.all()}
    grupos = grupos_guardados()
    for fila in filas:
        if fila.grupo not in grupos:
            grupos[fila.grupo] = Grupo.objects.create(nombre=fila.grupo)
        grupo = grupos[fila.grupo]
        tipo_archivo = getattr(fila, "tipo", "")
        m = existentes.get(fila.codigo)
        if m is None:
            Material.objects.create(
                codigo=fila.codigo,
                nombre=fila.nombre,
                grupo=grupo,
                unidad=fila.unidad,
                tipo=tipo_archivo or tipo_por_grupo(fila.grupo),
            )
        else:
            m.nombre, m.grupo, m.unidad, m.activo = fila.nombre, grupo, fila.unidad, True
            if tipo_archivo:  # si no viene en el archivo se respeta el tipo ya guardado
                m.tipo = tipo_archivo
            m.save()
    archivados = 0
    if desactivar_faltantes:
        archivados = Material.objects.filter(activo=True).exclude(codigo__in=set(df.codigo)).update(activo=False)
    r = analisis["resumen"]
    return {"creados": r["nuevos"], "actualizados": r["actualizados"], "desactivados": archivados, "resumen": r}
