"""`manage.py inventario_integridad`: qué hay en la base, para comparar antes y después de restaurar un respaldo (#192).

    python manage.py inventario_integridad --salida antes.json        # en la base de origen
    python manage.py inventario_integridad --comparar antes.json      # en la restaurada: falla si algo difiere

Por cada tabla guarda cuántas filas tiene y una huella de su contenido; de las firmas, los PDF y el logo, cuántos hay
y si su huella todavía coincide con la que se guardó. También compara los disparadores que protegen la bitácora y las
firmas. Solo lee, y el archivo no lleva datos: solo cuentas y huellas.
"""

import json
from collections import Counter
from pathlib import Path

from django.apps import apps
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.db.migrations.recorder import MigrationRecorder

from auditoria.integridad import ALTERADA, diagnosticar, huella

# Cambian solas con que alguien inicie sesión: no dicen nada de los datos
FUERA = {"django_session"}


def _tablas():
    nombres = {m._meta.db_table for m in apps.get_models(include_auto_created=True) if m._meta.managed} - FUERA
    filas = {}
    with connection.cursor() as c:
        for t in sorted(nombres):
            # La huella de cada fila, ordenadas: da lo mismo en qué orden físico quedaron al restaurar
            c.execute(
                f"SELECT count(*), md5(coalesce(string_agg(h, '' ORDER BY h), '')) "  # noqa: S608 (nombre del modelo)
                f"FROM (SELECT md5(t::text) AS h FROM {connection.ops.quote_name(t)} t) x"
            )
            n, h = c.fetchone()
            filas[t] = {"filas": n, "huella": h}
    return filas


def _protecciones():
    """Los disparadores que impiden cambiar la bitácora y las firmas, y cuántos índices y restricciones hay."""
    with connection.cursor() as c:
        c.execute(
            "SELECT c.relname || '.' || t.tgname FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid "
            "WHERE NOT t.tgisinternal AND t.tgenabled <> 'D' AND c.relnamespace = 'public'::regnamespace"
        )
        disparadores = sorted(x for (x,) in c.fetchall())
        c.execute("SELECT count(*) FROM pg_indexes WHERE schemaname = 'public'")
        indices = c.fetchone()[0]
        c.execute("SELECT count(*) FROM pg_constraint WHERE connamespace = 'public'::regnamespace")
        return {"disparadores": disparadores, "indices": indices, "restricciones": c.fetchone()[0]}


def _pdf(Modelo):
    """De los PDF guardados: cuántos hay y cuántos no coinciden con la huella que se anotó al generarlos."""
    n = mal = 0
    guardados = Modelo.objects.exclude(pdf_oficial=None).values_list("pdf_oficial", "pdf_sha256")
    for pdf, esperada in guardados.iterator(chunk_size=50):
        n += 1
        mal += huella(pdf) != esperada
    return {"guardados": n, "alterados": mal}


def inventario(carpeta):
    from configuracion.models import Empresa
    from recepcion.models import Recepcion
    from remisiones.models import VersionRemision

    firmas = Counter(estado for _, _, estado, _ in diagnosticar(carpeta))
    logo = Empresa.objects.values_list("logo", flat=True).first()
    return {
        "migraciones": sorted(f"{a}.{n}" for a, n in MigrationRecorder(connection).applied_migrations()),
        "tablas": _tablas(),
        "protecciones": _protecciones(),
        "documentos": {
            "firmas": dict(sorted(firmas.items())),
            "pdf_remision": _pdf(VersionRemision),
            "pdf_recepcion": _pdf(Recepcion),
            "logo": huella(logo) if logo else None,
        },
    }


def diferencias(antes, ahora, donde=""):
    if isinstance(antes, dict) and isinstance(ahora, dict):
        for k in sorted(set(antes) | set(ahora)):
            yield from diferencias(antes.get(k), ahora.get(k), f"{donde} › {k}" if donde else k)
    elif isinstance(antes, list) and isinstance(ahora, list):
        for x in sorted(set(antes) ^ set(ahora)):
            yield f"{donde}: {x} solo está {'antes' if x in antes else 'ahora'}"
    elif antes != ahora:
        yield f"{donde}: antes {antes}, ahora {ahora}"


class Command(BaseCommand):
    help = "Cuentas y huellas de toda la base, para comprobar un respaldo. No cambia nada."

    def add_arguments(self, parser):
        parser.add_argument("--salida", help="guardar el inventario en este archivo JSON")
        parser.add_argument("--comparar", help="compararlo con un inventario anterior; falla si algo difiere")

    def handle(self, *args, salida, comparar, **kw):
        inv = inventario(settings.MEDIA_ROOT)
        docs = inv["documentos"]
        filas = sum(t["filas"] for t in inv["tablas"].values())
        self.stdout.write(f"{len(inv['tablas'])} tablas, {filas} filas, {len(inv['migraciones'])} migraciones")
        self.stdout.write(
            f"Firmas: {sum(docs['firmas'].values())} · PDF de remisión: {docs['pdf_remision']['guardados']} · "
            f"soportes de recepción: {docs['pdf_recepcion']['guardados']} · logo: {'sí' if docs['logo'] else 'no'}"
        )
        if salida:
            Path(salida).write_text(json.dumps(inv, ensure_ascii=False, indent=1), encoding="utf-8")
        alterados = docs["pdf_remision"]["alterados"] + docs["pdf_recepcion"]["alterados"]
        alterados += docs["firmas"].get(ALTERADA, 0)
        if alterados:
            raise CommandError(f"{alterados} documento(s) o firma(s) no coinciden con su huella guardada.")
        if comparar:
            dif = list(diferencias(json.loads(Path(comparar).read_text(encoding="utf-8")), inv))
            if dif:
                raise CommandError("No es igual:\n  " + "\n  ".join(dif))
            self.stdout.write(self.style.SUCCESS("Igual al inventario anterior, tabla por tabla."))
