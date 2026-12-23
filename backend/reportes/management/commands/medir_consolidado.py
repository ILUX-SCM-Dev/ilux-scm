"""Mide el Excel consolidado con datos sintéticos (AUD-56, AUD-57): `manage.py medir_consolidado 500x50 --memoria`.

Crea las remisiones pedidas (cada una con su solicitud firmada, su PDF guardado y su recepción), arma el libro y
deshace todo: no deja nada en la base. Solo corre en desarrollo (DEBUG). No va en el CI: tarda.
"""

import os
import time
import tracemalloc
import uuid
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from catalogo.models import Grupo, Material
from proyectos.models import Cliente, Proyecto
from recepcion.models import Recepcion, RecepcionElemento
from remisiones.models import ElementoRemision, Remision, VersionRemision
from reportes.consolidado import consolidado
from solicitudes.models import Autorizacion, ElementoSolicitud, Solicitud

PDF = 50 * 1024  # lo que pesa un PDF oficial real
BASE = 900_000_000  # números de remisión lejos de los que haya


def sembrar(n, m, con_foto=True):
    """`n` remisiones recibidas de `m` elementos. Directo a la base: aquí se mide el Excel, no el flujo."""
    marca = uuid.uuid4().hex[:8]
    u = get_user_model().objects.create(username=f"medir_{marca}", first_name="Persona", last_name="De Prueba")
    u.is_superuser = True
    u.save()
    grupo = Grupo.objects.create(nombre=f"Medición {marca}")
    mats = Material.objects.bulk_create(
        Material(codigo=f"M{marca}-{i}", nombre=f"Cable de cobre calibre {i} para medición", grupo=grupo, unidad="MT")
        for i in range(m)
    )
    cliente = Cliente.objects.create(nombre=f"Cliente {marca}")
    proy = Proyecto.objects.create(nombre=f"Proyecto {marca}", cliente=cliente)
    ahora = timezone.now()
    comun = {"proyecto": {"codigo": "", "nombre": proy.nombre}, "cliente": {"nombre": cliente.nombre}}
    lineas = [
        {
            "material": x.pk,
            "codigo": x.codigo,
            "nombre": x.nombre,
            "unidad": "MT",
            "cantidad": "12.50",
            "pedido": "12.50",
            "pendiente": "0.00",
            "observacion": "",
        }
        for x in mats
    ]
    foto = {**comun, "solicitante": "Persona De Prueba", "generada_por": "Persona De Prueba", "elementos": lineas}
    sols = Solicitud.objects.bulk_create(
        Solicitud(
            numero=f"M-{marca}-{i}",
            solicitante=u,
            proyecto=proy,
            cliente=cliente,
            estado=Solicitud.Estado.REMISIONADA,
            enviada_en=ahora,
            fecha_requerida=ahora.date(),
        )
        for i in range(n)
    )
    ElementoSolicitud.objects.bulk_create(
        (
            ElementoSolicitud(solicitud=s, material=x, cantidad=Decimal("12.5"), orden=j)
            for s in sols
            for j, x in enumerate(mats)
        ),
        batch_size=2000,
    )
    Autorizacion.objects.bulk_create(
        Autorizacion(solicitud=s, tipo="LIDER", usuario=u, contenido=foto if con_foto else None) for s in sols
    )
    inicio = BASE + int(time.time()) % 1_000_000 * 10
    rems = Remision.objects.bulk_create(
        Remision(
            numero=inicio + i,
            solicitud=s,
            proyecto=proy,
            cliente=cliente,
            estado=Remision.Estado.RECIBIDA,
            creada_por=u,
            generada_por=u,
            generada_en=ahora + timedelta(seconds=i),
            conductor="Conductor De Prueba",
        )
        for i, s in enumerate(sols)
    )
    versiones = VersionRemision.objects.bulk_create(
        (
            VersionRemision(
                remision=r,
                numero=1,
                vigente=True,
                creada_por=u,
                contenido={**foto, "numero_texto": str(r.numero), "version": 1} if con_foto else None,
                pdf_oficial=os.urandom(PDF),
            )
            for r in rems
        ),
        batch_size=100,
    )
    filas = ElementoRemision.objects.bulk_create(
        (
            ElementoRemision(version=v, material=x, cantidad=Decimal("12.5"), pendiente=Decimal("0"), orden=j)
            for v in versiones
            for j, x in enumerate(mats)
        ),
        batch_size=2000,
    )
    recs = Recepcion.objects.bulk_create(
        (
            Recepcion(
                remision=r, version=v, receptor=u, firma_sha256="0" * 64, recibida_en=ahora, pdf_oficial=os.urandom(PDF)
            )
            for r, v in zip(rems, versiones, strict=True)
        ),
        batch_size=100,
    )
    RecepcionElemento.objects.bulk_create(
        (
            RecepcionElemento(recepcion=recs[i // m], elemento=e, resultado="RECIBIDO", recibido=e.cantidad)
            for i, e in enumerate(filas)
        ),
        batch_size=2000,
    )
    return u, proy


class Command(BaseCommand):
    help = "Mide tiempo, consultas, tamaño y memoria del Excel consolidado con datos sintéticos que no se guardan."

    def add_arguments(self, parser):
        parser.add_argument("casos", nargs="+", help="REMISIONESxELEMENTOS, por ejemplo 100x20 500x50")
        parser.add_argument("--memoria", action="store_true", help="mide la memoria pico (el tiempo sale inflado)")
        parser.add_argument("--sin-foto", action="store_true", help="como las de antes de guardar la foto")

    def handle(self, *args, casos, memoria, sin_foto, **kw):
        if not settings.DEBUG:
            raise CommandError("Solo en desarrollo: crea miles de filas de prueba (aunque después las deshace).")
        for caso in casos:
            n, m = (int(x) for x in caso.lower().split("x"))
            with transaction.atomic():
                usuario, proy = sembrar(n, m, not sin_foto)
                with connection.cursor() as c:
                    c.execute("ANALYZE")
                if memoria:
                    tracemalloc.start()
                t = time.perf_counter()
                with CaptureQueriesContext(connection) as q:
                    libro, acotado = consolidado(usuario, {"proyecto": proy.pk})
                t = time.perf_counter() - t
                pico = ""
                if memoria:
                    pico = f" · {tracemalloc.get_traced_memory()[1] / 1e6:.0f} MB de memoria pico"
                    tracemalloc.stop()
                self.stdout.write(
                    f"{caso}: {t:.1f} s · {len(q)} consultas · {len(libro) / 1e6:.2f} MB de Excel{pico}"
                    + (" · acotado" if acotado else "")
                )
                transaction.set_rollback(True)
