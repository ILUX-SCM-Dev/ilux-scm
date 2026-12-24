"""Después de la carga: ¿quedó todo bien guardado? Lo corre correr.sh dentro de la imagen, con
`manage.py shell -c`. No cambia nada. Termina con error si algo no cuadra."""

from django.db.models import Count

from auditoria.models import Registro
from configuracion.models import Consecutivo
from recepcion.models import Recepcion
from remisiones.despacho import saldo
from remisiones.models import Remision
from solicitudes.models import Solicitud

fallas = 0


def comprobar(que, bien, detalle=""):
    global fallas
    fallas += not bien
    print(("bien " if bien else "MAL  ") + que + (f" ({detalle})" if detalle else ""))


def repetidos(qs, campo):
    return list(qs.values(campo).annotate(n=Count("pk")).filter(n__gt=1).values_list(campo, flat=True)[:5])


def en_bitacora(modelo, accion):
    return set(Registro.objects.filter(modelo=modelo, accion=accion).values_list("objeto_id", flat=True))


enviadas = Solicitud.objects.exclude(numero__isnull=True).exclude(numero="")
generadas = Remision.objects.exclude(numero__isnull=True)
A, E = Registro.Accion, Remision.Estado

comprobar("ningún número de solicitud repetido", not repetidos(enviadas, "numero"), f"{enviadas.count()} con número")
comprobar("ningún número de remisión repetido", not repetidos(generadas, "numero"), f"{generadas.count()} generadas")
ultimo = Consecutivo.objects.get(tipo=Consecutivo.Tipo.REMISION).ultimo
comprobar("los números de remisión no saltan", generadas.count() == ultimo, f"el último es {ultimo}")
comprobar(
    "una sola recepción por remisión", not repetidos(Recepcion.objects, "remision"), f"{Recepcion.objects.count()}"
)
sin_firma = Recepcion.objects.filter(imagen_firma=None).count() + Recepcion.objects.filter(pdf_oficial=None).count()
comprobar("toda recepción tiene su firma y su soporte", not sin_firma)
mal = Remision.objects.filter(recepcion__isnull=False).exclude(estado__in=[E.RECIBIDA, E.RECIBIDA_NOVEDADES])
comprobar("toda remisión con recepción quedó recibida", not mal.exists(), f"{mal.count()} mal" if mal else "")
con_despacho = enviadas.filter(remisiones__isnull=False).distinct()
de_mas = [s.numero for s in con_despacho if any(f["enviado"] > f["pedido"] for f in saldo(s))]
comprobar("en estos recorridos nadie despachó más de lo pedido", not de_mas, ", ".join(de_mas[:5]))
for que, objetos, modelo, accion in (
    ("solicitud creada", Solicitud.objects, "solicitudes.Solicitud", A.CREAR),
    ("remisión generada", generadas, "remisiones.Remision", A.GENERAR),
    ("remisión despachada", Remision.objects.filter(despachada_en__isnull=False), "remisiones.Remision", A.DESPACHAR),
    ("remisión recibida", Remision.objects.filter(recepcion__isnull=False), "remisiones.Remision", A.RECIBIR),
):
    faltan = {str(x) for x in objetos.values_list("pk", flat=True)} - en_bitacora(modelo, accion)
    comprobar(f"toda {que} está en la bitácora", not faltan, f"faltan {len(faltan)}" if faltan else "")
if fallas:
    raise SystemExit(f"{fallas} comprobación(es) mal")
print("Todo cuadra.")
