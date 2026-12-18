from django.db.models import Count, Q
from rest_framework import mixins, viewsets

from cuentas.permisos import PuedeEscribir

from . import servicios
from .models import Cliente, Proyecto
from .serializers import ClienteSerializer, ProyectoSerializer


class _Base(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """Lo que tenga historial se archiva (D21); solo se elimina lo creado por error que nada usa (18 dic).
    Leer puede cualquiera con sesión."""

    permission_classes = [PuedeEscribir("proyectos.gestionar")]
    pagination_class = None

    def perform_create(self, serializer):
        servicios.guardar(self.request.user, serializer, self.request)

    def perform_update(self, serializer):
        servicios.guardar(self.request.user, serializer, self.request, version=self.request.data.get("version"))

    def perform_destroy(self, instance):
        servicios.eliminar(self.request.user, instance, self.request)

    def filtrar_archivado(self, qs):
        p = self.request.query_params
        if p.get("archivado") in ("0", "1"):
            return qs.filter(archivado=p["archivado"] == "1")
        if self.action == "list" and p.get("todos") != "1":
            return qs.filter(archivado=False)
        return qs


class ClienteViewSet(_Base):
    serializer_class = ClienteSerializer

    def get_queryset(self):
        qs = Cliente.objects.annotate(n_activos=Count("proyectos", filter=Q(proyectos__archivado=False)))
        q = (self.request.query_params.get("q") or "").strip()
        if q:
            qs = qs.filter(Q(nombre__icontains=q) | Q(nit__icontains=q))
        return self.filtrar_archivado(qs)


class ProyectoViewSet(_Base):
    serializer_class = ProyectoSerializer

    def get_queryset(self):
        qs = Proyecto.objects.select_related("cliente", "creado_por")
        p = self.request.query_params
        q = (p.get("q") or "").strip()
        if q:
            qs = qs.filter(Q(nombre__icontains=q) | Q(codigo__icontains=q) | Q(cliente__nombre__icontains=q))
        if p.get("cliente"):
            qs = qs.filter(cliente_id=p["cliente"])
        return self.filtrar_archivado(qs)
