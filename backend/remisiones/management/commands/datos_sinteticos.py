"""Llena una base de prueba con datos inventados que pasan por todos los estados del flujo.

La usan el simulacro de respaldo (docs/operacion/respaldos.md), el paquete de documentos de ejemplo, los manuales y la
prueba de carga. Todo entra por la capa de servicios, como lo haría una persona, así que las reglas, la bitácora, los
avisos, las fotos y los PDF oficiales quedan igual que en el uso real. Nunca trae datos de una empresa ni de personas.

    python manage.py datos_sinteticos --salida ../artefactos/escenarios.json

Solo corre en desarrollo (DEBUG) y con una base sin solicitudes: no se mezcla con datos de verdad.
"""

import io
import json
import math
import uuid
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from PIL import Image, ImageDraw

from catalogo.models import Grupo, Material
from configuracion.models import Empresa
from configuracion.servicios import actualizar_empresa, poner_logo
from cuentas.permisos import OPERATIVO
from proyectos.models import Cliente, Proyecto
from recepcion import servicios as recepcion
from remisiones import despacho
from solicitudes import servicios as solicitudes
from solicitudes.models import Solicitud

from .cargar_demo import CLAVE_DEMO

# Código, nombre, grupo, unidad, tipo. Inventados: no salen de ningún catálogo real
MATERIALES = [
    ("EJ-001", "Cable de cobre aislado 12 AWG negro", "Cables", "MT", "MATERIAL"),
    ("EJ-002", "Cable de cobre aislado 10 AWG rojo", "Cables", "MT", "MATERIAL"),
    ("EJ-003", "Tubo metálico EMT de 3/4 de pulgada", "Tubería", "UNIDAD", "MATERIAL"),
    ("EJ-004", "Unión EMT de 3/4 de pulgada", "Tubería", "UNIDAD", "MATERIAL"),
    ("EJ-005", "Curva EMT de 3/4 × 90°", "Tubería", "UNIDAD", "MATERIAL"),
    ("EJ-006", "Soldadura de estaño 60/40", "Consumibles", "KG", "MATERIAL"),
    ("EJ-007", "Cinta aislante de 19 mm × 20 m", "Consumibles", "UNIDAD", "MATERIAL"),
    (
        "EJ-008",
        "Tablero de distribución de 12 circuitos con puerta y espacio para totalizador",
        "Tableros",
        "UNIDAD",
        "MATERIAL",
    ),
    ("EJ-009", "Interruptor termomagnético 1 × 20 A", "Tableros", "UNIDAD", "MATERIAL"),
    ("EJ-010", "Luminaria LED hermética 2 × 18 W", "Iluminación", "UNIDAD", "MATERIAL"),
    ("EJ-011", "Taladro percutor de 1/2 pulgada", "Herramienta", "UNIDAD", "HERRAMIENTA"),
    ("EJ-012", "Escalera dieléctrica de tijera, 8 pasos", "Herramienta", "UNIDAD", "HERRAMIENTA"),
    ("EJ-013", "Arnés de cuerpo completo de 4 argollas", "Protección", "UNIDAD", "EQUIPO"),
    ("EJ-014", "Casco con barbuquejo", "Protección", "UNIDAD", "EQUIPO"),
]
LARGO = (
    "Transformador seco encapsulado en resina de 112,5 kVA, 13 200/208-120 V, con accesorios de montaje, ruedas "
    "orientables, sensores de temperatura y placa de características en español (referencia inventada nº 7 «Ñandú»)"
)


def firma_png(semilla=1, ancho=600, alto=220):
    """Un garabato distinto por persona, como el que sale del recuadro de firma del celular."""
    img = Image.new("RGB", (ancho, alto), "white")
    d = ImageDraw.Draw(img)
    puntos = [
        (
            ancho * (0.08 + 0.84 * i / 240),
            alto * (0.5 + 0.34 * math.sin(i / (6 + semilla)) * math.cos(i / (19 + 3 * semilla))),
        )
        for i in range(241)
    ]
    d.line(puntos, fill=(20, 24, 60), width=max(3, ancho // 160), joint="curve")
    d.line([(ancho * 0.1, alto * 0.86), (ancho * 0.86, alto * 0.8)], fill=(20, 24, 60), width=max(2, ancho // 220))
    b = io.BytesIO()
    img.save(b, "PNG", optimize=True)
    return b.getvalue()


def logo_png():
    img = Image.new("RGB", (480, 160), "white")
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((8, 8, 152, 152), 28, fill="#1C6E8C")
    d.polygon([(80, 30), (126, 122), (34, 122)], fill="white")
    d.rectangle((180, 52, 460, 74), fill="#1C6E8C")
    d.rectangle((180, 90, 380, 104), fill="#8FB8C6")
    b = io.BytesIO()
    img.save(b, "PNG")
    b.seek(0)
    b.name, b.size = "logo.png", b.getbuffer().nbytes
    return b


class Command(BaseCommand):
    help = "Llena una base de prueba vacía con datos inventados en todos los estados del flujo (solo desarrollo)."
    GRANDES = (50, 100, 200)  # documentos de varias páginas

    def add_arguments(self, parser):
        parser.add_argument("--salida", help="Archivo JSON con el id y el número de cada escenario.")
        parser.add_argument("--volumen", type=int, default=0, help="Solicitudes recibidas de relleno, además.")

    def handle(self, *args, salida, volumen, **opts):
        if not settings.DEBUG:
            raise CommandError("Solo corre en desarrollo: nunca en producción.")
        if Solicitud.objects.exists():
            raise CommandError("Esta base ya tiene solicitudes. Úsalo en una base recién migrada.")
        with transaction.atomic():
            self.base()
            self.escenarios()
            for i in range(volumen):
                self.recibida(f"relleno_{i + 1}", self.pedido(4 + i % 9))
        if salida:
            ruta = Path(salida)
            ruta.parent.mkdir(parents=True, exist_ok=True)
            ruta.write_text(json.dumps(self.hecho, ensure_ascii=False, indent=1), encoding="utf-8")
        self.stdout.write(self.style.SUCCESS(f"Listo: {len(self.hecho)} escenarios. Usuarios de demo y «operativo2»."))

    # ------------------------------------------------------------ base

    def base(self):
        call_command(
            "cargar_demo",
            catalogo="(sin catálogo real)",
            identidad="(sin identidad real)",
            verbosity=0,
            stdout=io.StringIO(),
        )
        User = get_user_model()
        if not User.objects.filter(username="operativo2").exists():
            u = User.objects.create_user("operativo2", "", CLAVE_DEMO, first_name="Operativa", last_name="Segunda")
            u.groups.add(Group.objects.get(name=OPERATIVO))
        for n in ("admin", "almacen", "lider", "director", "operativo", "operativo2"):
            setattr(self, n, User.objects.get(username=n))
        e = Empresa.actual()
        actualizar_empresa(
            self.admin,
            {
                "nombre": "Empresa de Ejemplo S.A.S.",
                "nit": "900.000.000-0",
                "direccion": "Calle 1 # 2-3, Ciudad de Ejemplo",
                "telefono": "604 000 0000",
                "correo": "contacto@ejemplo.local",
                "formato_remision_codigo": "EJ-F-01",
                "formato_remision_version": "01",
                "formato_remision_vigencia": timezone.localdate().replace(month=1, day=1),
                "formato_solicitud_codigo": "EJ-F-02",
                "formato_solicitud_version": "01",
                "formato_recepcion_codigo": "EJ-F-03",
                "formato_recepcion_version": "01",
            },
            version=e.version,
        )
        poner_logo(self.admin, logo_png())
        self.m = {}
        filas = MATERIALES + [("EJ-015", LARGO[:255], "Equipos", "UNIDAD", "MATERIAL")]
        filas += [
            (f"EJ-{n:03}", f"Accesorio de prueba n.º {n}", "Accesorios", "UNIDAD", "MATERIAL") for n in range(16, 226)
        ]
        for codigo, nombre, grupo, unidad, tipo in filas:
            g, _ = Grupo.objects.get_or_create(nombre=grupo)
            self.m[codigo] = Material.objects.get_or_create(
                codigo=codigo, defaults={"nombre": nombre, "grupo": g, "unidad": unidad, "tipo": tipo}
            )[0]
        largo = Cliente.objects.create(
            nombre="Consorcio de Infraestructura Eléctrica y Telecomunicaciones del Norte de Ejemplo S.A.S. E.S.P."
        )
        self.obra = Proyecto.objects.filter(archivado=False).order_by("id").first()
        self.obra_larga = Proyecto.objects.create(
            cliente=largo,
            nombre="Red de media tensión y montaje de la subestación «El Peñón» – Etapa 2 (bloques A, B y C)",
            codigo="EJ-2030-017",
        )
        self.hecho = {}

    # ------------------------------------------------------------ pasos

    def pedido(self, n=5):
        """Los primeros n materiales: cantidades con decimales donde la unidad los admite."""
        filas = []
        for i, m in enumerate(list(self.m.values())[:n]):
            filas.append({"material": m, "cantidad": Decimal("12.5") if m.admite_decimales else Decimal(2 + i % 9)})
        return filas

    def crear(self, elementos, **campos):
        datos = {
            "proyecto": self.obra,
            "fecha_requerida": timezone.localdate() + timedelta(days=5),
            "tipo_material": True,
            "actividades": ["Tender el cable de los circuitos 1 a 4", "Montar el tablero y rotular los circuitos"],
            "observaciones": "Entregar en la portería antes de las 8:00 a. m.",
            "numero_servicio": 12500,
            "tecnicos": 2,
            "auxiliares": 1,
            "horas": Decimal("7.5"),
            "dias": 3,
            "horario": "DIURNO",
            "vehiculo_empresa": True,
            "viaticos": False,
            "elementos": elementos,
        }
        return solicitudes.crear(self.operativo, {**datos, **campos})

    def enviada(self, elementos, **campos):
        s = self.crear(elementos, **campos)
        return solicitudes.enviar(self.operativo, s, version=s.version)

    def autorizada(self, elementos, **campos):
        s = self.enviada(elementos, **campos)
        return solicitudes.aprobar_revision(self.lider, s, firma=firma_png(2), version=s.version)

    def generada(self, sol, elementos=None, es_ultima=False):
        rem, _ = despacho.preparar(self.almacen, sol)
        if elementos is not None:
            rem = despacho.editar(self.almacen, rem, elementos, version=rem.version)
        return despacho.generar(self.almacen, rem, es_ultima=es_ultima, version=rem.version)

    def despachada(self, sol, elementos=None, es_ultima=False, conductor="Conductor de Ejemplo"):
        rem = self.generada(sol, elementos, es_ultima)
        return despacho.despachar(self.almacen, rem, conductor, version=rem.version)

    def recibir(self, rem, novedades=None, version=None, quien=None, tam=(600, 220)):
        """`novedades`: {código: (cantidad, texto)}; lo demás llegó bien. Firmada en el celular hace unos minutos."""
        v = rem.versiones.get(numero=version) if version else rem.vigente
        filas = []
        for e in v.elementos.select_related("material"):
            n = (novedades or {}).get(e.material.codigo)
            filas.append(
                {"elemento": e.pk, "resultado": "NOVEDAD", "recibido": Decimal(n[0]), "novedad": n[1]}
                if n
                else {"elemento": e.pk, "resultado": "RECIBIDO"}
            )
        return recepcion.recibir(
            quien or self.operativo2,
            rem,
            id=uuid.uuid4(),
            version=v.numero,
            elementos=filas,
            firma=firma_png(5, *tam),
            firmada_en=timezone.now() - timedelta(minutes=12),
        )

    def recibida(self, nombre, elementos, **kw):
        s = self.autorizada(elementos)
        rem = self.despachada(s, es_ultima=True)
        self.anotar(nombre, s, rem, self.recibir(rem, **kw))

    def anotar(self, nombre, sol=None, rem=None, rec=None):
        d = {}
        if sol is not None:
            sol.refresh_from_db()
            d |= {"solicitud": str(sol.pk), "solicitud_numero": sol.numero, "solicitud_estado": sol.estado}
        if rem is not None:
            rem.refresh_from_db()
            d |= {
                "remision": str(rem.pk),
                "remision_numero": rem.numero_texto,
                "remision_estado": rem.estado,
                "version_vigente": rem.vigente.numero,
            }
        if rec is not None:
            d |= {"recepcion": str(rec.pk), "version_firmada": rec.version.numero}
        self.hecho[nombre] = d

    # ------------------------------------------------------------ escenarios

    def escenarios(self):
        c = self.m
        # Solicitudes en cada estado
        self.anotar("solicitud_borrador", self.crear(self.pedido(2)))
        self.anotar("solicitud_en_revision", self.enviada(self.pedido(4)))
        s = self.enviada(self.pedido(3))
        self.anotar(
            "solicitud_devuelta",
            solicitudes.devolver(self.lider, s, "Falta decir en qué bloque se instala.", version=s.version),
        )
        s = self.enviada(self.pedido(3), tipo_cotizacion=True, numero_cotizacion_interna="COT-EJ-045")
        s = solicitudes.aprobar_revision(self.lider, s, firma=firma_png(2), version=s.version)
        self.anotar("solicitud_pendiente_cliente", s)
        s = self.enviada(self.pedido(6), tipo_cotizacion=True, numero_cotizacion_interna="COT-EJ-046")
        s = solicitudes.aprobar_revision(self.lider, s, firma=firma_png(2), version=s.version)
        s = solicitudes.marcar_aprobacion_cliente(self.lider, s, nota="Aprobada por correo", version=s.version)
        self.anotar("solicitud_cotizacion", s)
        s = self.enviada(self.pedido(5))
        s = solicitudes.aprobar_revision(self.lider, s, version=s.version)
        self.anotar("solicitud_pendiente_autorizacion", s)
        s = self.enviada(self.pedido(8), proyecto=self.obra_larga, observaciones="Observación extensa. " * 40)
        s = solicitudes.aprobar_revision(self.lider, s, version=s.version)
        self.anotar("solicitud_autorizada", solicitudes.firmar(self.director, s, firma_png(3), version=s.version))
        s = self.enviada(self.pedido(4))
        self.anotar(
            "solicitud_cancelada",
            solicitudes.cancelar(self.lider, s, "El cliente aplazó la obra.", version=s.version),
        )
        # Remisiones
        s = self.autorizada(self.pedido(6))
        self.anotar("remision_v1", s, self.generada(s))
        s = self.autorizada(self.pedido(6))
        rem = self.despachada(s)
        rem = despacho.modificar(
            self.almacen,
            rem,
            [
                {"material": c["EJ-001"], "cantidad": Decimal("10.25")},
                {"material": c["EJ-003"], "cantidad": Decimal(4)},
            ],
            "Se corrige la cantidad de cable y se retiran los accesorios.",
            version=rem.version,
        )
        self.anotar("remision_v2", s, rem)
        s = self.autorizada(self.pedido(8))
        rem = self.despachada(
            s,
            [
                {"material": c["EJ-001"], "cantidad": Decimal("5.25")},
                {"material": c["EJ-003"], "cantidad": Decimal(2), "observacion": "Salen del segundo lote"},
            ],
        )
        self.recibir(rem)
        self.anotar("remision_con_saldo", s, self.despachada(s, [{"material": c["EJ-001"], "cantidad": Decimal("3")}]))
        s = self.autorizada(self.pedido(5))
        self.anotar("remision_despachada", s, self.despachada(s, es_ultima=True))
        s = self.autorizada(self.pedido(4))
        rem = self.despachada(s)
        self.anotar(
            "remision_anulada",
            s,
            despacho.anular(self.almacen, rem, "Se generó por error sobre otra obra.", version=rem.version),
        )
        s = self.autorizada(self.pedido(4))
        rem = self.despachada(s)
        self.anotar(
            "remision_no_entregada",
            s,
            despacho.no_entregada(self.almacen, rem, "La vía estaba cerrada por un derrumbe.", version=rem.version),
        )
        # Recepciones
        self.recibida("recepcion_normal", self.pedido(5))
        self.recibida(
            "recepcion_con_novedades",
            self.pedido(8),
            novedades={
                "EJ-001": ("10.5", "Llegaron 2 metros menos; el rollo venía cortado."),
                "EJ-003": ("0", "No llegó ningún tubo."),
                "EJ-008": ("9", "Llegó un tablero con la puerta golpeada. " * 5),
            },
            tam=(1200, 260),
        )
        s = self.autorizada(self.pedido(5))
        rem = self.despachada(s)
        rem = despacho.modificar(
            self.almacen,
            rem,
            [{"material": c["EJ-001"], "cantidad": Decimal("8")}, {"material": c["EJ-004"], "cantidad": Decimal(3)}],
            "Sale menos cable del pedido.",
            version=rem.version,
        )
        self.anotar("recepcion_sobre_version_anterior", s, rem, self.recibir(rem, version=1, tam=(320, 300)))
        s = self.autorizada(self.pedido(4))
        rem = self.despachada(s)
        rec = self.recibir(rem)
        rem.refresh_from_db()
        rem = despacho.modificar(
            self.almacen,
            rem,
            [
                {"material": c["EJ-001"], "cantidad": Decimal("12")},
                {"material": c["EJ-002"], "cantidad": Decimal("12.5")},
            ],
            "Corrección después de recibir: el cable negro enviado eran 12 metros.",
            version=rem.version,
        )
        self.anotar("version_2_con_firma_en_la_1", s, rem, rec)
        for n in self.GRANDES:
            self.recibida(f"documento_{n}_materiales", self.pedido(n + 1)[1:] if n < 200 else self.pedido(n))
