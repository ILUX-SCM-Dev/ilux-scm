from collections import Counter
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from catalogo.services import ErrorImportacion, importar


class Command(BaseCommand):
    help = "Importa o actualiza el catálogo desde un Excel o CSV (por código)."

    def add_arguments(self, parser):
        parser.add_argument("archivo")
        parser.add_argument(
            "--desactivar-faltantes",
            action="store_true",
            help="Marca como inactivos los materiales que no vienen en el archivo.",
        )
        parser.add_argument(
            "--vista-previa", action="store_true", help="Revisa el archivo y dice qué haría, sin guardar nada."
        )

    def handle(self, *args, archivo, desactivar_faltantes, vista_previa, **opts):
        ruta = Path(archivo)
        if not ruta.exists():
            raise CommandError(f"No existe: {ruta}")
        try:
            r = importar(ruta, ruta.name, desactivar_faltantes, vista_previa=vista_previa)
        except ErrorImportacion as exc:
            raise CommandError(str(exc)) from exc
        if vista_previa:
            return self.mostrar(r)
        self.stdout.write(
            self.style.SUCCESS(
                f"Catálogo listo: {r['creados']} creados, {r['actualizados']} actualizados, "
                f"{r['desactivados']} desactivados."
            )
        )

    def mostrar(self, r):
        """La misma vista previa de la pantalla (#67). Termina con error si hay filas por corregir."""
        n = r["resumen"]
        escribir = self.stdout.write
        escribir(f"Filas leídas: {n['filas']}. No se guardó nada.")
        escribir(f"  Nuevos: {n['nuevos']}   Cambian: {n['actualizados']}   Iguales: {n['sin_cambios']}")
        if n["a_archivar"]:
            escribir(self.style.WARNING(f"  Se archivarían {n['a_archivar']} que no vienen en el archivo."))
        if r["grupos_nuevos"]:
            escribir("Grupos que se crearían: " + ", ".join(g or "(vacío)" for g in r["grupos_nuevos"]))
        if r["muestra"]:
            escribir("Algunos cambios:")
        for m in r["muestra"][:10]:
            detalle = "; ".join(f"{campo}: {a} → {b}" for campo, (a, b) in m["cambios"].items())
            escribir(f"  {m['codigo']} {m['nombre']} ({detalle or m['accion']})")
        if n["errores"]:
            escribir(self.style.ERROR(f"Filas por corregir: {n['errores']}"))
            for motivo, veces in Counter(e["motivo"] for e in r["errores"]).most_common():
                escribir(f"  {veces} × {motivo}")
            for e in r["errores"]:
                escribir(f"  Fila {e['fila']} [{e['codigo'] or 'sin código'}]: {e['motivo']}")
            if n["errores"] > len(r["errores"]):
                escribir(f"  … y {n['errores'] - len(r['errores'])} más.")
            raise CommandError("El archivo no se puede cargar hasta corregir esas filas.")
        escribir(self.style.SUCCESS("El archivo se puede cargar."))
