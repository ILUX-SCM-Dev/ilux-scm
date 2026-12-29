"""API de la recepción (#48–#50). `remision/<token>/` abre la remisión del QR; POST `recepciones/` recibe y firma
(también desde la cola sin señal, con Idempotency-Key)."""

from django.db import transaction
from django.db.models import Prefetch, prefetch_related_objects
from django.http import HttpResponse
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from configuracion.consecutivos import formato_remision
from configuracion.models import Empresa
from cuentas.permisos import puede
from remisiones.documentos import QR_NO_ES_REMISION, remision_de_token
from remisiones.models import ElementoRemision, Remision, VersionRemision
from remisiones.serializers import FirmaEntradaSerializer
from sincronizacion.idempotencia import idempotente

from . import documentos, servicios
from .models import RecepcionElemento

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


VIGENTES = Prefetch(
    "versiones",
    queryset=VersionRemision.objects.filter(vigente=True)
    .defer("pdf_oficial")
    .prefetch_related(
        Prefetch("elementos", ElementoRemision.objects.select_related("material").order_by("orden", "id"), "leidos")
    ),
    to_attr="vigentes",
)


def para_recibir(rem, empresa=None):
    """La remisión tal como la ve quien recibe: la versión vigente, con los nombres y las unidades de su foto (AUD-36,
    AUD-50). Es también lo que descarga el celular para recibir sin señal: ahí vienen muchas, y por eso la versión
    se lee con VIGENTES (AUD-73)."""
    if not hasattr(rem, "vigentes"):
        prefetch_related_objects([rem], VIGENTES)
    v = rem.vigentes[0]
    datos = servicios.datos_de_la_version(v, v.leidos)
    sol = rem.solicitud
    elementos = []
    for e in v.leidos:
        elementos.append(
            {
                "id": e.pk,
                "material": e.material_id,
                **datos[e.material_id],
                "cantidad": str(e.cantidad),
                "observacion": e.observacion,
            }
        )
    recepcion = servicios.resumen(rem.recepcion) if hasattr(rem, "recepcion") else None
    return {
        "id": str(rem.pk),
        "numero_texto": formato_remision(rem.numero, empresa),
        "estado": rem.estado,
        "estado_nombre": rem.get_estado_display(),
        "version": v.numero,
        "solicitud_numero": sol.numero,
        "proyecto_nombre": rem.proyecto.nombre,
        "cliente_nombre": rem.cliente.nombre if rem.cliente_id else "",
        "conductor": rem.conductor,
        "despachada_en": rem.despachada_en,
        "elementos": elementos,
        "recepcion": recepcion,
    }


def _puede_ver(u):
    return puede(u, "remision.recibir") or puede(u, "remision.ver_todas")


class RemisionDelQrView(APIView):
    """Con sesión y perfil que recibe (o que ve los despachos): la remisión del QR. Sin sesión: 401, nada más."""

    def get(self, request, token):
        if not _puede_ver(request.user):
            raise PermissionDenied("Tu perfil no recibe remisiones.")
        rid = remision_de_token(token)
        rem = (
            Remision.objects.select_related("solicitud", "proyecto", "cliente").filter(pk=rid).first() if rid else None
        )
        if rem is None or rem.estado == Remision.Estado.EN_PREPARACION:
            raise NotFound(QR_NO_ES_REMISION)
        servicios.avisar_sin_despachar(request.user, rem)
        motivo = servicios.motivo_no_recibible(rem)
        return Response({**para_recibir(rem), "no_recibible": motivo[1] if motivo else ""})


class ResultadoEntrada(serializers.Serializer):
    elemento = serializers.IntegerField()
    resultado = serializers.ChoiceField(choices=RecepcionElemento.Resultado.choices)
    recibido = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0, required=False, allow_null=True)
    novedad = serializers.CharField(max_length=2000, allow_blank=True, required=False, default="")


class RecibirEntrada(serializers.Serializer):
    id = serializers.UUIDField()
    remision = serializers.UUIDField()
    version = serializers.IntegerField(min_value=1)
    firmada_en = serializers.DateTimeField(required=False, allow_null=True, default=None)
    elementos = ResultadoEntrada(many=True, allow_empty=False)
    firma = serializers.CharField()

    def validate_firma(self, v):
        s = FirmaEntradaSerializer(data={"imagen": v})
        if not s.is_valid():
            raise serializers.ValidationError(s.errors["imagen"])
        return s.validated_data["imagen"]


class RecepcionesView(APIView):
    @transaction.atomic  # la recepción y su clave se guardan juntas, como en las solicitudes (AUD-63)
    @idempotente  # la cola del celular la reenvía con Idempotency-Key (D11)
    def post(self, request):
        e = RecibirEntrada(data=request.data)
        e.is_valid(raise_exception=True)
        d = e.validated_data
        rem = Remision.objects.filter(pk=d["remision"]).first()
        if rem is None:
            raise NotFound("Esa remisión no existe.")
        servicios.recibir(
            request.user,
            rem,
            id=d["id"],
            version=d["version"],
            elementos=d["elementos"],
            firma=d["firma"],
            firmada_en=d["firmada_en"],
            request=request,
        )
        rem.refresh_from_db()
        return Response(para_recibir(rem), status=status.HTTP_201_CREATED)


class SoporteView(APIView):
    """GET: el PDF del soporte de recepción (#51). El permiso y el armado de los viejos están en el servicio."""

    def get(self, request, pk):
        rec = servicios.soporte(request.user, pk, request)
        resp = HttpResponse(bytes(rec.pdf_oficial), content_type="application/pdf")
        resp["Content-Disposition"] = f'attachment; filename="{documentos.nombre_archivo(rec)}"'
        return resp


class SoporteExcelView(APIView):
    """GET: el Excel del soporte de recepción (#51). Se arma al pedirlo; el permiso está en el servicio."""

    def get(self, request, pk):
        rec, contenido = servicios.soporte_excel(request.user, pk, request)
        resp = HttpResponse(contenido, content_type=XLSX)
        resp["Content-Disposition"] = f'attachment; filename="{documentos.nombre_archivo(rec, "xlsx")}"'
        return resp


def paquete(usuario):
    """Sin señal (D11, 05-sin-conexion): para el perfil que recibe, todas las remisiones que aún se pueden recibir.
    También las de un proyecto archivado: el material ya salió para la obra (AUD-108)."""
    if not puede(usuario, "remision.recibir"):
        return []
    qs = (
        Remision.objects.filter(estado__in=servicios.RECIBIBLES, recepcion__isnull=True)
        .select_related("solicitud", "proyecto", "cliente", "recepcion")  # así `hasattr` no consulta por cada una
        .prefetch_related(VIGENTES)
        .order_by("-despachada_en")[:200]
    )
    empresa = Empresa.actual()  # una vez, no por remisión (AUD-73)
    return [para_recibir(r, empresa) for r in qs]
