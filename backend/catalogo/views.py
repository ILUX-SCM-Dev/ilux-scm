from django.db import transaction
from django.db.models import Q
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from auditoria.models import Registro
from auditoria.servicios import diferencias, instantanea, registrar
from cuentas.permisos import Puede, PuedeEscribir
from notificaciones.eventos import publicar

from .models import Grupo, Material
from .serializers import GrupoSerializer, MaterialCompactoSerializer, MaterialSerializer
from .services import ErrorImportacion, importar


class FiltrosMateriales(serializers.Serializer):
    """Uno que no vale responde 400 `validacion`, nunca 500 (AUD-69)."""

    search = serializers.CharField(required=False, allow_blank=True, max_length=255)
    tipo = serializers.CharField(required=False, allow_blank=True)
    grupo = serializers.CharField(required=False, allow_blank=True)
    activo = serializers.CharField(required=False, allow_blank=True)
    todos = serializers.CharField(required=False, allow_blank=True)


class MaterialViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = MaterialSerializer
    permission_classes = [PuedeEscribir("catalogo.gestionar")]

    CAMPOS = ["codigo", "nombre", "grupo", "unidad", "tipo", "activo"]

    @transaction.atomic
    def perform_create(self, serializer):
        m = serializer.save()
        registrar(Registro.Accion.CREAR, objeto=m, cambios=instantanea(m, self.CAMPOS), request=self.request)
        publicar("catalogo.cambio", "*", todos=True)  # los celulares refrescan su copia (D22)

    @transaction.atomic
    def perform_update(self, serializer):
        # Se lee de la base: la validación de DRF ya pudo haber cambiado los atributos de serializer.instance
        antes = instantanea(Material.objects.select_related("grupo").get(pk=serializer.instance.pk), self.CAMPOS)
        m = serializer.save()
        cambios = diferencias(antes, instantanea(m, self.CAMPOS))
        if cambios:
            # Archivar es poner activo=False: un elemento con historial nunca se borra (D19)
            registrar(Registro.Accion.MODIFICAR, objeto=m, cambios=cambios, request=self.request)
            publicar("catalogo.cambio", "*", todos=True)

    def get_queryset(self):
        qs = Material.objects.select_related("grupo")
        f = FiltrosMateriales(data=self.request.query_params)
        f.is_valid(raise_exception=True)
        p = f.validated_data
        if p.get("activo") in ("0", "1"):
            qs = qs.filter(activo=p["activo"] == "1")
        elif self.action == "list" and p.get("todos") != "1":
            qs = qs.filter(activo=True)
        if p.get("tipo"):
            qs = qs.filter(tipo=p["tipo"].upper())
        if p.get("grupo"):
            qs = qs.filter(grupo__nombre=p["grupo"])
        q = p.get("search")
        if q:
            cond = Q()
            for palabra in q.split():
                cond &= Q(nombre__icontains=palabra) | Q(codigo__icontains=palabra)
            qs = qs.filter(cond)
        return qs

    @action(detail=False, methods=["get"], url_path="catalogo")
    def catalogo(self, request):
        """Catálogo completo (solo activos), sin paginar: se guarda en el dispositivo."""
        qs = Material.objects.select_related("grupo").filter(activo=True)
        return Response(MaterialCompactoSerializer(qs, many=True).data)

    @action(detail=False, methods=["get"], url_path=r"por-codigo/(?P<codigo>[^/]+)")
    def por_codigo(self, request, codigo):
        m = Material.objects.select_related("grupo").filter(codigo__iexact=codigo.strip()).first()
        if not m:
            raise NotFound("No existe un material con ese código.")
        if not m.activo:
            raise ValidationError("Ese material está inactivo en el catálogo.")
        return Response(MaterialSerializer(m).data)


class GrupoListView(APIView):
    def get(self, request):
        return Response(GrupoSerializer(Grupo.objects.all(), many=True).data)


def _si(valor):
    return str(valor or "").lower() in ("1", "true", "si", "sí")


class ImportarCatalogoView(APIView):
    """POST con vista_previa=1: analiza y no cambia nada. Sin ella: aplica (solo si no hay filas con error)."""

    permission_classes = [Puede("catalogo.gestionar")]

    def post(self, request):
        archivo = request.FILES.get("archivo")
        if not archivo:
            raise ValidationError("Adjunta un archivo en el campo 'archivo'.")
        desactivar = _si(request.data.get("desactivar_faltantes"))
        previa = _si(request.data.get("vista_previa") or request.query_params.get("vista_previa"))
        try:
            with transaction.atomic():
                resultado = importar(
                    archivo,
                    archivo.name,
                    desactivar,
                    vista_previa=previa,
                    confirmar_archivar=request.data.get("confirmar_archivar"),
                )
                if not previa:
                    registrar(
                        Registro.Accion.IMPORTAR,
                        modelo="catalogo.Material",
                        objeto_texto=archivo.name[:255],
                        cambios=resultado["resumen"],
                        request=request,
                    )
                    publicar("catalogo.cambio", "*", todos=True)
        except ErrorImportacion as exc:
            return Response({"detail": str(exc), "codigo": exc.codigo}, status=status.HTTP_400_BAD_REQUEST)
        return Response(resultado, status=status.HTTP_200_OK)
