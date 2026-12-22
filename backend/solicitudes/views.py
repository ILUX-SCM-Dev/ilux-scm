from django.db import transaction
from django.db.models import Count, Prefetch, Q
from django.http import HttpResponse
from django.utils.dateparse import parse_datetime
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import APIException, NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from auditoria.models import Registro
from cuentas.permisos import puede
from remisiones.models import Remision
from sincronizacion.idempotencia import idempotente

from . import documentos, servicios
from .models import Autorizacion, Solicitud
from .serializers import (
    ComentarioSerializer,
    EntradaSolicitudSerializer,
    FirmaSerializer,
    MotivoSerializer,
    NotaSerializer,
    SolicitudListaSerializer,
    SolicitudSerializer,
)

E = Solicitud.Estado
PARA_ALMACEN = servicios.PARA_ALMACEN


def fecha_dispositivo(request):
    """Hora real del celular cuando la acción se hizo sin señal (D11); la manda la cola en X-Fecha-Dispositivo."""
    v = request.headers.get("X-Fecha-Dispositivo")
    try:
        return parse_datetime(v) if v else None
    except ValueError:
        return None


def visibles(user):
    """Qué solicitudes ve cada perfil. Los borradores ajenos no los ve nadie (son del solicitante)."""
    qs = Solicitud.objects.select_related("proyecto__cliente", "cliente", "solicitante")
    propias = Q(solicitante=user)
    if puede(user, "solicitud.ver_todas"):
        return qs.filter(propias | ~Q(estado=E.EN_ELABORACION))
    if puede(user, "solicitud.ver_autorizadas"):
        return qs.filter(propias | Q(estado__in=PARA_ALMACEN))
    return qs.filter(propias)


XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class SinNumero(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "sin_numero"

    def __init__(self):
        super().__init__(
            {
                "detail": "Esta solicitud aún no tiene número oficial: se le asigna al enviarla a revisión.",
                "codigo": "sin_numero",
            }
        )


class SolicitudViewSet(
    mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet
):
    permission_classes = [IsAuthenticated]

    def get_serializer_class(self):
        return SolicitudListaSerializer if self.action == "list" else SolicitudSerializer

    def get_queryset(self):
        qs = visibles(self.request.user)
        p = self.request.query_params
        if p.get("mias") == "1":
            qs = qs.filter(solicitante=self.request.user)
        if p.get("estado"):
            qs = qs.filter(estado__in=[e.upper() for e in p["estado"].split(",")])
        if p.get("proyecto"):
            qs = qs.filter(proyecto_id=p["proyecto"])
        if p.get("cotizacion") in ("0", "1"):  # con o sin la casilla Cotización (D2)
            qs = qs.filter(tipo_cotizacion=p["cotizacion"] == "1")
        numero = (p.get("numero") or "").strip()
        if numero:
            qs = qs.filter(numero__icontains=numero)
        q = (p.get("q") or "").strip()
        if q:
            qs = qs.filter(
                Q(numero__icontains=q)
                | Q(proyecto__nombre__icontains=q)
                | Q(proyecto__cliente__nombre__icontains=q)
                | Q(solicitante__first_name__icontains=q)
                | Q(solicitante__last_name__icontains=q)
            )
        if self.action == "list":
            # Bandeja de almacén (#39): cuántos elementos y quién firmó, sin una consulta por fila
            qs = qs.annotate(total_elementos=Count("elementos", distinct=True)).prefetch_related(
                Prefetch("autorizaciones", queryset=Autorizacion.objects.select_related("usuario").order_by("fecha")),
                # Quién está preparando el despacho (#40): la bandeja lo muestra para no duplicar trabajo
                Prefetch(
                    "remisiones",
                    queryset=Remision.objects.filter(estado=Remision.Estado.EN_PREPARACION).select_related(
                        "creada_por"
                    ),
                    to_attr="preparaciones",
                ),
            )
            # Con Count(), Django no aplica el orden de Meta (GROUP BY): sin un orden explícito las páginas podrían
            # repetir o saltarse solicitudes. La bandeja ordena por la fecha requerida más cercana (#39)
            if p.get("orden") == "requerida":
                qs = qs.order_by("fecha_requerida", "numero", "id")
            else:
                qs = qs.order_by("-creada_en", "id")
        return qs

    def _responder(self, sol, codigo=status.HTTP_200_OK):
        sol = visibles(self.request.user).filter(pk=sol.pk).first() or sol
        return Response(SolicitudSerializer(sol, context={"request": self.request}).data, status=codigo)

    def _sol(self, pk):
        sol = visibles(self.request.user).filter(pk=pk).first()
        if sol is None:
            raise NotFound("No existe esa solicitud o no la puedes ver.")
        return sol

    @transaction.atomic
    @idempotente  # la cola del celular la reenvía con Idempotency-Key (#25)
    def create(self, request):
        s = EntradaSolicitudSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        datos = dict(s.validated_data)
        datos.pop("version", None)
        sol = servicios.crear(request.user, datos, request, fecha_dispositivo(request))
        return self._responder(sol, status.HTTP_201_CREATED)

    @transaction.atomic
    @idempotente
    def partial_update(self, request, pk=None):
        sol = self._sol(pk)
        s = EntradaSolicitudSerializer(data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        datos = dict(s.validated_data)
        if "version" not in datos:  # AUD-07: sin la versión de la pantalla no se edita
            raise ValidationError({"version": ["Falta la versión de la solicitud que estabas viendo."]})
        version = datos.pop("version")
        datos.pop("id", None)
        sol = servicios.editar(request.user, sol, datos, version, request, fecha_dispositivo(request))
        return self._responder(sol)

    def _accion(self, request, pk, ser, fn):
        sol = self._sol(pk)
        s = ser(data=request.data)
        s.is_valid(raise_exception=True)
        return self._responder(fn(sol, s.validated_data))

    @action(detail=True, methods=["post"])
    @transaction.atomic
    @idempotente
    def enviar(self, request, pk=None):
        return self._accion(
            request,
            pk,
            MotivoSerializer,
            lambda sol, d: servicios.enviar(request.user, sol, d["version"], request, fecha_dispositivo(request)),
        )

    @action(detail=True, methods=["post"])
    @transaction.atomic
    @idempotente
    def devolver(self, request, pk=None):
        return self._accion(
            request,
            pk,
            ComentarioSerializer,
            lambda sol, d: servicios.devolver(request.user, sol, d["comentario"], d["version"], request),
        )

    @action(detail=True, methods=["post"], url_path="aprobar-revision")
    @transaction.atomic
    @idempotente
    def aprobar_revision(self, request, pk=None):
        return self._accion(
            request,
            pk,
            FirmaSerializer,
            lambda sol, d: servicios.aprobar_revision(request.user, sol, d["firma"], d["version"], request),
        )

    @action(detail=True, methods=["post"], url_path="aprobacion-cliente")
    @transaction.atomic
    @idempotente
    def aprobacion_cliente(self, request, pk=None):
        return self._accion(
            request,
            pk,
            NotaSerializer,
            lambda sol, d: servicios.marcar_aprobacion_cliente(request.user, sol, d["nota"], d["version"], request),
        )

    @action(detail=True, methods=["post"])
    @transaction.atomic
    @idempotente
    def firmar(self, request, pk=None):
        return self._accion(
            request,
            pk,
            FirmaSerializer,
            lambda sol, d: servicios.firmar(request.user, sol, d["firma"], d["version"], request),
        )

    @action(detail=True, methods=["post"])
    @transaction.atomic
    @idempotente
    def cancelar(self, request, pk=None):
        return self._accion(
            request,
            pk,
            MotivoSerializer,
            lambda sol, d: servicios.cancelar(
                request.user, sol, d["motivo"], d["version"], request, fecha_dispositivo(request)
            ),
        )

    def _con_numero(self, pk):
        """El PDF y el Excel salen con el número oficial (#37): un borrador que nunca se envió no tiene."""
        sol = self._sol(pk)
        if not sol.numero:
            raise SinNumero()
        return sol

    @action(detail=True, methods=["get"])
    def pdf(self, request, pk=None):
        """Se genera cuando se pide y no se guarda (D25). La imagen de las firmas solo para quien la ve (D1)."""
        sol = self._con_numero(pk)
        resp = HttpResponse(
            documentos.generar_pdf(sol, puede(request.user, "solicitud.ver_firmas")), content_type="application/pdf"
        )
        resp["Content-Disposition"] = f'attachment; filename="{documentos.nombre_archivo(sol, "pdf")}"'
        return resp

    @action(detail=True, methods=["get"])
    def excel(self, request, pk=None):
        sol = self._con_numero(pk)
        resp = HttpResponse(documentos.generar_excel(sol), content_type=XLSX)
        resp["Content-Disposition"] = f'attachment; filename="{documentos.nombre_archivo(sol, "xlsx")}"'
        return resp

    @action(detail=True, methods=["get"])
    def historial(self, request, pk=None):
        """Bitácora de la solicitud (#34): quién cambió qué, con el valor anterior y el nuevo. Solo para quienes ven
        la bitácora (líder, director, administrador). Sin IP ni dispositivo: eso queda en el panel de bitácora."""
        if not puede(request.user, "bitacora.ver"):
            raise NotFound()
        sol = self._sol(pk)
        registros = (
            Registro.objects.filter(modelo="solicitudes.Solicitud", objeto_id=str(sol.pk))
            .select_related("usuario")
            .order_by("fecha", "id")
        )
        return Response(
            [
                {
                    "fecha": r.fecha,
                    "usuario_nombre": (r.usuario.get_full_name() or r.usuario.username) if r.usuario else "Sistema",
                    "accion": r.accion,
                    "accion_nombre": r.get_accion_display(),
                    "cambios": r.cambios,
                    "detalle": r.detalle,
                }
                for r in registros
            ]
        )

    @action(detail=True, methods=["get"], url_path=r"firmas/(?P<autorizacion>\d+)")
    def firma(self, request, pk=None, autorizacion=None):
        # D1: la imagen de la firma solo para la líder, el director y el administrador
        if not puede(request.user, "solicitud.ver_firmas"):
            raise NotFound()
        a = self._sol(pk).autorizaciones.select_related("imagen_firma").filter(pk=autorizacion).first()
        if a is None or a.imagen_firma is None:
            raise NotFound()
        r = HttpResponse(bytes(a.imagen_firma.png), content_type="image/png")
        r["Cache-Control"] = "private, no-store"
        return r
