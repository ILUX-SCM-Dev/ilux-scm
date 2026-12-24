"""API de la preparación del despacho (#40): `/api/despachos/`.

Vive aparte de `/api/remisiones/`, que sigue siendo del prototipo (y de la cola de los celulares) hasta #46.
"""

from decimal import Decimal

from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction
from django.db.models import Count, Q
from django.db.models.functions import Coalesce, TruncDate
from django.http import HttpResponse
from django.utils.functional import cached_property
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from auditoria import consulta
from catalogo.models import Material
from configuracion.consecutivos import formato_remision
from configuracion.models import Empresa
from cuentas.permisos import puede
from reportes.api import ListaDeTexto
from solicitudes.views import visibles

from . import despacho, documentos
from .models import Remision

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _nombre(u):
    return (u.get_full_name() or u.username) if u else ""


class ElementoEntrada(serializers.Serializer):
    material = serializers.PrimaryKeyRelatedField(queryset=Material.objects.all())
    cantidad = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0.01"), max_value=Decimal("9999999999.99")
    )
    observacion = serializers.CharField(max_length=255, allow_blank=True, required=False, default="")


class PrepararEntrada(serializers.Serializer):
    solicitud = serializers.UUIDField()


class EditarEntrada(serializers.Serializer):
    version = serializers.IntegerField(min_value=1)
    elementos = ElementoEntrada(many=True)


class VersionEntrada(serializers.Serializer):
    version = serializers.IntegerField(min_value=1)


class CerrarEntrada(VersionEntrada):
    solicitud = serializers.UUIDField()
    motivo = serializers.CharField(max_length=1000, allow_blank=True, required=False, default="")


class DespacharEntrada(VersionEntrada):
    conductor = serializers.CharField(max_length=300, allow_blank=True)


class MotivoEntrada(VersionEntrada):
    motivo = serializers.CharField(max_length=2000, allow_blank=True)


class ModificarEntrada(MotivoEntrada):
    elementos = ElementoEntrada(many=True, allow_empty=True)


class GenerarEntrada(VersionEntrada):
    es_ultima = serializers.BooleanField(default=False)


class RemisionLista(serializers.ModelSerializer):
    estado_nombre = serializers.CharField(source="get_estado_display", read_only=True)
    solicitud_numero = serializers.CharField(source="solicitud.numero", read_only=True)
    proyecto_nombre = serializers.SerializerMethodField()
    creada_por_nombre = serializers.SerializerMethodField()
    generada_por_nombre = serializers.SerializerMethodField()
    despachada_por_nombre = serializers.SerializerMethodField()
    numero_texto = serializers.SerializerMethodField()
    total_elementos = serializers.IntegerField(read_only=True)
    # #171: quién la recibió y cuándo se firmó (en el celular o, si no lo trae, al llegar al servidor)
    recibida_por_nombre = serializers.SerializerMethodField()
    recibida_el = serializers.SerializerMethodField()

    class Meta:
        model = Remision
        fields = [
            "id",
            "numero",
            "numero_texto",
            "estado",
            "estado_nombre",
            "solicitud",
            "solicitud_numero",
            "proyecto_nombre",
            "creada_por_nombre",
            "creada_en",
            "actualizada_en",
            "es_ultima",
            "generada_en",
            "generada_por_nombre",
            "conductor",
            "despachada_en",
            "despachada_por_nombre",
            "total_elementos",
            "version",
            "recibida_por_nombre",
            "recibida_el",
        ]

    @cached_property
    def _empresa(self):
        # Una vez por respuesta: `Remision.numero_texto` la lee (con su logo) en cada fila (AUD-72)
        return Empresa.actual()

    def get_numero_texto(self, o):
        return formato_remision(o.numero, self._empresa)

    def _recepcion(self, o):
        try:
            return o.recepcion
        except ObjectDoesNotExist:
            return None

    def get_recibida_por_nombre(self, o):
        rec = self._recepcion(o)
        return _nombre(rec.receptor) if rec else ""

    def get_recibida_el(self, o):
        rec = self._recepcion(o)
        return (
            serializers.DateTimeField().to_representation(rec.firmada_en_dispositivo or rec.recibida_en)
            if rec
            else None
        )

    def get_creada_por_nombre(self, o):
        return _nombre(o.creada_por)

    def get_proyecto_nombre(self, o):
        p = o.proyecto if o.proyecto_id else o.solicitud.proyecto
        return p.nombre if p else ""

    def get_generada_por_nombre(self, o):
        return _nombre(o.generada_por)

    def get_despachada_por_nombre(self, o):
        return _nombre(o.despachada_por)


class RemisionDetalle(RemisionLista):
    total_elementos = None
    solicitud_datos = serializers.SerializerMethodField()
    elementos = serializers.SerializerMethodField()
    pedido = serializers.SerializerMethodField()
    acciones = serializers.SerializerMethodField()
    origen = serializers.SerializerMethodField()
    contenido_sha256 = serializers.SerializerMethodField()
    versiones = serializers.SerializerMethodField()
    recepcion = serializers.SerializerMethodField()
    anulada_por_nombre = serializers.SerializerMethodField()
    no_entregada_por_nombre = serializers.SerializerMethodField()

    class Meta(RemisionLista.Meta):
        fields = [f for f in RemisionLista.Meta.fields if f != "total_elementos"] + [
            "solicitud_datos",
            "elementos",
            "pedido",
            "acciones",
            "origen",
            "contenido_sha256",
            "versiones",
            "version_vigente",
            "recepcion",
            "anulada_en",
            "anulada_por_nombre",
            "motivo_anulacion",
            "no_entregada_en",
            "no_entregada_por_nombre",
            "motivo_no_entrega",
        ]

    version_vigente = serializers.SerializerMethodField()

    def get_version_vigente(self, o):
        return self._vigente(o).numero

    def _vigente(self, o):
        # Una sola consulta por remisión para la versión vigente (la usan elementos, origen y los nombres)
        if not hasattr(o, "_vigente_cache"):
            o._vigente_cache = o.vigente
        return o._vigente_cache

    def get_origen(self, o):
        """AUD-36: de dónde salen los datos que se muestran. «preparacion»: copia de trabajo, con el catálogo de
        hoy. «generada»: la foto guardada al emitirla (no cambia). «actual»: generada antes de que existiera la foto;
        se muestra con los datos de hoy y se dice."""
        if o.estado == Remision.Estado.EN_PREPARACION:
            return "preparacion"
        return "generada" if self._vigente(o).contenido else "actual"

    def get_solicitud_datos(self, o):
        s = o.solicitud
        foto = self._vigente(o).contenido or {}
        return {
            "id": str(s.pk),
            "numero": s.numero,
            "estado": s.estado,
            "estado_nombre": s.get_estado_display(),
            # Generada: proyecto y cliente tal como se emitieron (D21, AUD-36); en preparación, los de la solicitud
            "proyecto_nombre": (foto.get("proyecto") or {}).get("nombre")
            if foto
            else (s.proyecto.nombre if s.proyecto_id else ""),
            "cliente_nombre": (foto.get("cliente") or {}).get("nombre", "")
            if foto
            else (s.cliente.nombre if s.cliente_id else ""),
            "solicitante_nombre": _nombre(s.solicitante),
            "fecha_requerida": s.fecha_requerida,
            "observaciones": s.observaciones,
        }

    def get_elementos(self, o):
        v = self._vigente(o)
        if v.contenido:
            # AUD-36: lo emitido, tal cual. `admite_decimales` y `activo` no aplican: ya no se edita
            return [{**e, "id": None, "admite_decimales": None, "activo": None} for e in v.contenido["elementos"]]
        return [
            {
                "id": e.pk,
                "material": e.material_id,
                "codigo": e.material.codigo,
                "nombre": e.material.nombre,
                "unidad": e.material.unidad,
                "admite_decimales": e.material.admite_decimales,
                "activo": e.material.activo,
                "cantidad": str(e.cantidad),
                "pendiente": None if e.pendiente is None else str(e.pendiente),
                "observacion": e.observacion,
            }
            for e in v.elementos.select_related("material")
        ]

    def get_contenido_sha256(self, o):
        return self._vigente(o).contenido_sha256 or None

    def get_pedido(self, o):
        # Lo que pidió la solicitud (intacta, §7.2) y lo que falta por enviar
        return [
            {
                "material": m.pk,
                "codigo": m.codigo,
                "nombre": m.nombre,
                "unidad": m.unidad,
                "pedido": str(pedido),
                "pendiente": str(pendiente),
            }
            for m, pedido, pendiente in despacho.pendientes(o.solicitud).values()
        ]

    def get_acciones(self, o):
        u = self.context["request"].user
        if o.estado == Remision.Estado.EN_PREPARACION:
            return ["editar", "descartar", "generar"] if puede(u, "remision.preparar") else []
        acciones = []
        if puede(u, "remision.preparar"):
            if o.estado in despacho.DESPACHABLES:
                acciones.append("despachar")
            if o.estado in despacho.MODIFICABLES:
                acciones.append("modificar")
        if o.estado == Remision.Estado.DESPACHADA and puede(u, "remision.pendiente_entrega"):
            acciones.append("no_entregada")
        if o.estado in despacho.ANULABLES and puede(u, "remision.anular"):
            acciones.append("anular")
        return acciones

    def get_versiones(self, o):
        """#44: todas las versiones, la más nueva primero, con lo que llevaba cada una (de su foto)."""
        if o.estado == Remision.Estado.EN_PREPARACION:
            return []
        return [
            {
                "numero": v.numero,
                "vigente": v.vigente,
                "motivo": v.motivo,
                "creada_en": v.creada_en,
                "creada_por_nombre": _nombre(v.creada_por),
                "contenido_sha256": v.contenido_sha256 or None,
                "elementos": (v.contenido or {}).get("elementos"),
                "pdf_oficial": bool(v.pdf_sha256),
            }
            for v in o.versiones.select_related("creada_por").defer("pdf_oficial").order_by("-numero")
        ]

    def get_recepcion(self, o):
        """#48–#50: quién recibió, cuándo, sobre qué versión y las novedades de cada elemento."""
        from recepcion.servicios import resumen

        return resumen(o.recepcion, self._vigente(o)) if hasattr(o, "recepcion") else None

    def get_anulada_por_nombre(self, o):
        return _nombre(o.anulada_por)

    def get_no_entregada_por_nombre(self, o):
        return _nombre(o.no_entregada_por)


class FiltrosDespachos(serializers.Serializer):
    """Los filtros del listado (#46, #171): uno que no vale responde 400 `validacion`, nunca una lista vacía."""

    solicitud = serializers.UUIDField(required=False)
    estado = ListaDeTexto(required=False, allow_blank=True)
    generadas = serializers.ChoiceField(choices=["1"], required=False, allow_blank=True)
    q = serializers.CharField(required=False, allow_blank=True, max_length=100)
    proyecto = serializers.IntegerField(required=False, min_value=1)
    cliente = serializers.IntegerField(required=False, min_value=1)
    receptor = serializers.IntegerField(required=False, min_value=1)
    desde = serializers.DateField(required=False)
    hasta = serializers.DateField(required=False)
    recibida_desde = serializers.DateField(required=False)
    recibida_hasta = serializers.DateField(required=False)

    def validate_estado(self, v):
        v = [e.upper() for e in v]
        malos = [e for e in v if e not in Remision.Estado.values]
        if malos:
            raise serializers.ValidationError(f"Estado desconocido: {', '.join(malos)}.")
        return v

    def validate(self, d):
        for ini, fin in (("desde", "hasta"), ("recibida_desde", "recibida_hasta")):
            if d.get(ini) and d.get(fin) and d[ini] > d[fin]:
                raise serializers.ValidationError({fin: ["La fecha final es anterior a la inicial."]})
        return d


class DespachoViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    def get_serializer_class(self):
        return RemisionLista if self.action == "list" else RemisionDetalle

    def get_queryset(self):
        if not puede(self.request.user, "remision.ver_todas"):
            raise PermissionDenied("Tu perfil no ve los despachos.")
        qs = Remision.objects.select_related(
            "solicitud__proyecto",
            "solicitud__cliente",
            "proyecto",
            "solicitud__solicitante",
            "creada_por",
            "generada_por",
            "despachada_por",
            "anulada_por",
            "no_entregada_por",
            "recepcion__receptor",  # #171: quién la recibió, sin una consulta por fila
        ).defer("recepcion__pdf_oficial")  # el PDF guardado no viaja en cada fila (AUD-65)
        if self.action != "list":
            return qs
        f = FiltrosDespachos(data=self.request.query_params)
        f.is_valid(raise_exception=True)
        p = f.validated_data
        if p.get("solicitud"):
            qs = qs.filter(solicitud_id=p["solicitud"])
        if p.get("estado"):
            qs = qs.filter(estado__in=p["estado"])
        # Historial de remisiones (#46): solo las generadas, con búsqueda, proyecto y fechas de generación
        if p.get("generadas"):
            qs = qs.exclude(estado=Remision.Estado.EN_PREPARACION)
        q = (p.get("q") or "").strip()
        if q:
            filtro = (
                Q(solicitud__numero__icontains=q)
                | Q(proyecto__nombre__icontains=q)
                | Q(conductor__icontains=q)
                | Q(cliente__nombre__icontains=q)  # #171: también por cliente y por quién recibió
                | Q(recepcion__receptor__first_name__icontains=q)
                | Q(recepcion__receptor__last_name__icontains=q)
            )
            if q.isdecimal():  # isdigit() acepta «²», que int() no puede leer (AUD-69)
                filtro |= Q(numero=int(q))
            qs = qs.filter(filtro)
        if p.get("proyecto"):
            qs = qs.filter(proyecto_id=p["proyecto"])
        if p.get("cliente"):  # el que quedó copiado en la remisión (D21)
            qs = qs.filter(cliente_id=p["cliente"])
        if p.get("receptor"):
            qs = qs.filter(recepcion__receptor_id=p["receptor"])
        if p.get("desde"):
            qs = qs.filter(generada_en__date__gte=p["desde"])
        if p.get("hasta"):
            qs = qs.filter(generada_en__date__lte=p["hasta"])
        if p.get("recibida_desde") or p.get("recibida_hasta"):
            # La fecha de la firma en el celular o, si no la trae, la de llegada (la regla del PDF y del Excel).
            # TruncDate usa el día de Colombia (TIME_ZONE)
            qs = qs.annotate(
                dia_recibida=TruncDate(Coalesce("recepcion__firmada_en_dispositivo", "recepcion__recibida_en"))
            )
            if p.get("recibida_desde"):
                qs = qs.filter(dia_recibida__gte=p["recibida_desde"])
            if p.get("recibida_hasta"):
                qs = qs.filter(dia_recibida__lte=p["recibida_hasta"])
        # Orden explícito: con Count() no se aplica el de Meta y la paginación podría repetir filas
        return qs.annotate(
            total_elementos=Count("versiones__elementos", filter=Q(versiones__vigente=True))  # AUD-41
        ).order_by("-creada_en", "id")

    def _rem(self, pk):
        rem = self.get_queryset().filter(pk=pk).first()
        if rem is None:
            raise NotFound("No existe ese despacho.")
        return rem

    def _responder(self, rem, codigo=status.HTTP_200_OK):
        return Response(RemisionDetalle(self._rem(rem.pk), context={"request": self.request}).data, status=codigo)

    @transaction.atomic
    def create(self, request):
        """Preparar el despacho de una solicitud (o seguir con la preparación que ya estaba abierta)."""
        if not puede(request.user, "remision.preparar"):  # el permiso antes que los datos (403, no 400)
            raise PermissionDenied("Solo almacén prepara despachos.")
        e = PrepararEntrada(data=request.data)
        e.is_valid(raise_exception=True)
        sol = visibles(request.user).filter(pk=e.validated_data["solicitud"]).first()
        if sol is None:
            raise NotFound("No existe esa solicitud o no la puedes ver.")
        rem, creada = despacho.preparar(request.user, sol, request)
        return self._responder(rem, status.HTTP_201_CREATED if creada else status.HTTP_200_OK)

    @transaction.atomic
    def partial_update(self, request, pk=None):
        e = EditarEntrada(data=request.data)
        e.is_valid(raise_exception=True)
        rem = despacho.editar(
            request.user, self._rem(pk), e.validated_data["elementos"], e.validated_data["version"], request
        )
        return self._responder(rem)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def descartar(self, request, pk=None):
        e = VersionEntrada(data=request.data)
        e.is_valid(raise_exception=True)
        sol = despacho.descartar(request.user, self._rem(pk), e.validated_data["version"], request)
        return Response({"solicitud": str(sol.pk), "solicitud_estado": sol.estado})

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def generar(self, request, pk=None):
        """Generar la remisión (#41): número, estado Generada y, si es la última, la solicitud se cierra (D5)."""
        e = GenerarEntrada(data=request.data)
        e.is_valid(raise_exception=True)
        rem = despacho.generar(
            request.user, self._rem(pk), e.validated_data["es_ultima"], e.validated_data["version"], request
        )
        return self._responder(rem)

    def _solicitud(self, request, pk):
        sol = visibles(request.user).filter(pk=pk).first()
        if sol is None:
            raise NotFound("No existe esa solicitud o no la puedes ver.")
        return sol

    @action(detail=False, methods=["get"], permission_classes=[IsAuthenticated])
    def saldo(self, request):
        """Saldo de la solicitud entre todas sus remisiones (#42). Lo ve quien ve la solicitud, también el operativo
        que la hizo: qué le enviaron y qué falta."""
        sol = self._solicitud(request, request.query_params.get("solicitud"))
        filas = despacho.saldo(sol)
        return Response(
            {
                "solicitud": str(sol.pk),
                "elementos": [
                    {**f, "pedido": str(f["pedido"]), "enviado": str(f["enviado"]), "pendiente": str(f["pendiente"])}
                    for f in filas
                ],
                "remisiones": sol.remisiones.filter(estado__in=despacho.ENVIADAS).count(),
                "puede_cerrar": despacho.puede_cerrar(request.user, sol),
            }
        )

    @action(detail=False, methods=["post"])
    @transaction.atomic
    def cerrar(self, request):
        """Cerrar el despacho sin generar otra remisión (#42): la solicitud queda Remisionada completamente."""
        e = CerrarEntrada(data=request.data)
        e.is_valid(raise_exception=True)
        sol = despacho.cerrar(
            request.user,
            self._solicitud(request, e.validated_data["solicitud"]),
            e.validated_data["motivo"],
            e.validated_data["version"],
            request,
        )
        return Response({"solicitud": str(sol.pk), "estado": sol.estado, "version": sol.version})

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def despachar(self, request, pk=None):
        """Despachar (#43): nombre de quien la lleva, obligatorio (D15). La remisión pasa a Despachada."""
        e = DespacharEntrada(data=request.data)
        e.is_valid(raise_exception=True)
        rem = despacho.despachar(
            request.user, self._rem(pk), e.validated_data["conductor"], e.validated_data["version"], request
        )
        return self._responder(rem)

    @action(detail=False, methods=["get"])
    def conductores(self, request):
        """Nombres de conductores ya usados, para sugerir (D15). Solo almacén los necesita."""
        if not puede(request.user, "remision.preparar"):
            raise PermissionDenied("Solo almacén despacha.")
        return Response(despacho.conductores(request.query_params.get("q", "")))

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def modificar(self, request, pk=None):
        """#44 (D7): versión nueva con motivo; la anterior se conserva."""
        e = ModificarEntrada(data=request.data)
        e.is_valid(raise_exception=True)
        d = e.validated_data
        rem = despacho.modificar(request.user, self._rem(pk), d["elementos"], d["motivo"], d["version"], request)
        return self._responder(rem)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def anular(self, request, pk=None):
        """#44 (D7): con motivo; el número no se reutiliza."""
        e = MotivoEntrada(data=request.data)
        e.is_valid(raise_exception=True)
        rem = despacho.anular(
            request.user, self._rem(pk), e.validated_data["motivo"], e.validated_data["version"], request
        )
        return self._responder(rem)

    @action(detail=True, methods=["post"], url_path="no-entregada")
    @transaction.atomic
    def no_entregada(self, request, pk=None):
        """#44 (D29): Despachada → Pendiente de entrega, con motivo."""
        e = MotivoEntrada(data=request.data)
        e.is_valid(raise_exception=True)
        rem = despacho.no_entregada(
            request.user, self._rem(pk), e.validated_data["motivo"], e.validated_data["version"], request
        )
        return self._responder(rem)

    @action(detail=True, methods=["get"])
    def historial(self, request, pk=None):
        """#165: quién hizo qué en esta remisión, con el valor anterior y el nuevo. Como el de la solicitud, solo para
        quienes ven la bitácora; a los demás (almacén incluido), 404. Requiere conexión (fuera de D11)."""
        if not puede(request.user, "bitacora.ver"):
            raise NotFound()
        return Response([consulta.fila(r) for r in despacho.historial(request.user, self._rem(pk))])

    # ------------------------------------------------------------------ #45: documentos y QR

    def _version_pedida(self, rem):
        n = self.request.query_params.get("version")
        if not n:
            return None
        v = rem.versiones.filter(numero=n).first() if str(n).isdecimal() else None
        if v is None:
            raise NotFound("No existe esa versión.")
        return v

    def _generada(self, pk):
        rem = self._rem(pk)
        if rem.estado == Remision.Estado.EN_PREPARACION:
            raise NotFound("Una preparación no tiene documento: se genera al generar la remisión.")
        return rem

    @action(detail=True, methods=["get"])
    def pdf(self, request, pk=None):
        """Sin `version`: PDF de consulta de la vigente, con lo que ha pasado después. Con `version=N`: el PDF oficial
        de esa versión, guardado al emitirla (D25); si es de antes del #45, se arma y se guarda la primera vez."""
        rem = self._generada(pk)
        v = self._version_pedida(rem)
        if v is None:
            contenido = documentos.generar_pdf(rem, request=request)
            nombre = documentos.nombre_archivo(rem, "pdf")
        else:
            with transaction.atomic():
                v = rem.versiones.select_for_update().get(pk=v.pk)
                documentos.guardar_oficial(rem, v, request)
            contenido = bytes(v.pdf_oficial)
            nombre = documentos.nombre_archivo(rem, "pdf", v.numero)
        resp = HttpResponse(contenido, content_type="application/pdf")
        resp["Content-Disposition"] = f'attachment; filename="{nombre}"'
        return resp

    @action(detail=True, methods=["get"])
    def excel(self, request, pk=None):
        rem = self._generada(pk)
        v = self._version_pedida(rem)
        resp = HttpResponse(documentos.generar_excel(rem, v), content_type=XLSX)
        nombre = documentos.nombre_archivo(rem, "xlsx", v.numero if v else None)
        resp["Content-Disposition"] = f'attachment; filename="{nombre}"'
        return resp

    @action(detail=False, methods=["get"], url_path=r"qr/(?P<token>[^/]+)")
    def qr(self, request, token=None):
        """El QR del PDF: con sesión y permiso, dice qué remisión es. Sin sesión no responde nada (401)."""
        rid = documentos.remision_de_token(token)
        rem = self.get_queryset().filter(pk=rid).first() if rid else None
        if rem is None:
            raise NotFound("Ese código no corresponde a una remisión.")
        return Response({"id": str(rem.pk), "numero_texto": rem.numero_texto, "estado": rem.estado})
