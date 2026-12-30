from decimal import Decimal

from rest_framework import serializers

from catalogo.models import Material
from cuentas.permisos import puede
from proyectos.models import Proyecto
from remisiones.serializers import FirmaEntradaSerializer

from . import servicios
from .models import Solicitud

# ---------------------------------------------------------------- entrada


class ElementoEntradaSerializer(serializers.Serializer):
    material = serializers.PrimaryKeyRelatedField(
        queryset=Material.objects.all(),
        error_messages={"does_not_exist": "Un elemento de la lista ya no existe en el catálogo. Quítalo y elige otro."},
    )
    cantidad = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"))
    observacion = serializers.CharField(max_length=255, allow_blank=True, required=False, default="")


class EntradaSolicitudSerializer(serializers.Serializer):
    """Lo que escribe el solicitante (o la líder en la revisión). Nunca trae `estado` ni `numero`."""

    id = serializers.UUIDField(required=False)  # lo genera el celular (D11)
    # Obligatoria al editar (AUD-07); al crear no aplica (la vista lo decide)
    version = serializers.IntegerField(required=False, write_only=True, min_value=1)
    proyecto = serializers.PrimaryKeyRelatedField(
        queryset=Proyecto.objects.all(),
        allow_null=True,
        required=False,
        error_messages={"does_not_exist": "Ese proyecto ya no existe. Elige otro."},
    )
    fecha_requerida = serializers.DateField(allow_null=True, required=False)
    numero_servicio = serializers.IntegerField(min_value=1, allow_null=True, required=False)
    numero_cotizacion_interna = serializers.CharField(max_length=40, allow_blank=True, required=False)
    tipo_material = serializers.BooleanField(required=False)
    tipo_herramientas = serializers.BooleanField(required=False)
    tipo_equipo_seguridad = serializers.BooleanField(required=False)
    tipo_cotizacion = serializers.BooleanField(required=False)
    observaciones = serializers.CharField(allow_blank=True, required=False)
    tecnicos = serializers.IntegerField(min_value=0, max_value=999, allow_null=True, required=False)
    auxiliares = serializers.IntegerField(min_value=0, max_value=999, allow_null=True, required=False)
    horas = serializers.DecimalField(
        max_digits=6, decimal_places=2, min_value=Decimal("0"), allow_null=True, required=False
    )
    dias = serializers.IntegerField(min_value=0, max_value=999, allow_null=True, required=False)
    horario = serializers.ChoiceField(choices=Solicitud.Horario.choices, allow_blank=True, required=False)
    vehiculo_empresa = serializers.BooleanField(required=False)
    viaticos = serializers.BooleanField(required=False)
    elementos = ElementoEntradaSerializer(many=True, required=False)
    actividades = serializers.ListField(
        child=serializers.CharField(max_length=2000, allow_blank=True), required=False, max_length=100
    )

    def validate_elementos(self, v):
        if len(v) > 300:
            raise serializers.ValidationError("Máximo 300 elementos por solicitud.")
        return v


# Los límites de los textos son los mismos que pone la pantalla (AUD-130)
class MotivoSerializer(serializers.Serializer):
    version = serializers.IntegerField(min_value=1)  # obligatoria (AUD-07)
    motivo = serializers.CharField(max_length=2000, allow_blank=True, required=False, default="")


class ComentarioSerializer(serializers.Serializer):
    version = serializers.IntegerField(min_value=1)  # obligatoria (AUD-07)
    comentario = serializers.CharField(max_length=2000, allow_blank=True, required=False, default="")


class NotaSerializer(serializers.Serializer):
    version = serializers.IntegerField(min_value=1)  # obligatoria (AUD-07)
    nota = serializers.CharField(max_length=500, allow_blank=True, required=False, default="")


class FirmaSerializer(serializers.Serializer):
    version = serializers.IntegerField(min_value=1)  # obligatoria (AUD-07)
    firma = serializers.CharField(required=False, allow_blank=True, default="")

    def validate_firma(self, v):
        if not v:
            return None
        s = FirmaEntradaSerializer(data={"imagen": v})
        s.is_valid(raise_exception=False)
        if s.errors:
            raise serializers.ValidationError(s.errors["imagen"])
        return s.validated_data["imagen"]


# ---------------------------------------------------------------- salida


def _nombre(u):
    return (u.get_full_name() or u.username) if u else ""


class SolicitudListaSerializer(serializers.ModelSerializer):
    numero_mostrado = serializers.SerializerMethodField()
    estado_nombre = serializers.CharField(source="get_estado_display", read_only=True)
    proyecto_nombre = serializers.SerializerMethodField()
    cliente_nombre = serializers.SerializerMethodField()
    solicitante_nombre = serializers.SerializerMethodField()
    # Bandeja de almacén (#39). Solo en el listado (la vista los prepara sin una consulta por fila)
    total_elementos = serializers.SerializerMethodField()
    firmas = serializers.SerializerMethodField()
    preparacion = serializers.SerializerMethodField()

    class Meta:
        model = Solicitud
        fields = [
            "id",
            "numero",
            "numero_mostrado",
            "estado",
            "estado_nombre",
            "proyecto",
            "proyecto_nombre",
            "cliente_nombre",
            "solicitante",
            "solicitante_nombre",
            "fecha_requerida",
            "numero_servicio",  # el panel de la líder lo muestra en cada registro (#33)
            "tipo_cotizacion",
            "creada_en",
            "enviada_en",
            "version",
            "total_elementos",
            "firmas",
            "preparacion",
        ]

    def get_numero_mostrado(self, o):
        return o.numero or "Provisional"

    def get_proyecto_nombre(self, o):
        return o.proyecto.nombre if o.proyecto_id else ""

    def get_cliente_nombre(self, o):
        # Enviada: la copia guardada. Borrador: el cliente actual del proyecto
        if o.cliente_id:
            return o.cliente.nombre
        return o.proyecto.cliente.nombre if o.proyecto_id else ""

    def get_solicitante_nombre(self, o):
        return _nombre(o.solicitante)

    def get_total_elementos(self, o):
        return getattr(o, "total_elementos", None)

    def get_preparacion(self, o):
        # Despacho en preparación (#40): quién lo abrió, para que otra persona de almacén no empiece otro
        p = getattr(o, "preparaciones", None)
        if not p:
            return None
        return {"id": str(p[0].pk), "por": _nombre(p[0].creada_por), "desde": p[0].creada_en}

    def get_firmas(self, o):
        # Quién firmó la autorización y cuándo; nunca la imagen (D1)
        return [
            {"usuario_nombre": _nombre(a.usuario), "tipo": a.tipo, "fecha": a.fecha} for a in o.autorizaciones.all()
        ]


class SolicitudSerializer(SolicitudListaSerializer):
    # El detalle ya trae los elementos y las autorizaciones completos: los resúmenes del listado sobran
    total_elementos = None
    firmas = None
    preparacion = None
    elementos = serializers.SerializerMethodField()
    actividades = serializers.SerializerMethodField()
    devoluciones = serializers.SerializerMethodField()
    aprobacion_cliente = serializers.SerializerMethodField()
    autorizaciones = serializers.SerializerMethodField()
    acciones = serializers.SerializerMethodField()
    espera_aprobacion_cliente = serializers.SerializerMethodField()

    class Meta(SolicitudListaSerializer.Meta):
        fields = [
            f for f in SolicitudListaSerializer.Meta.fields if f not in ("total_elementos", "firmas", "preparacion")
        ] + [
            "numero_cotizacion_interna",
            "tipo_material",
            "tipo_herramientas",
            "tipo_equipo_seguridad",
            "observaciones",
            "tecnicos",
            "auxiliares",
            "horas",
            "dias",
            "horario",
            "vehiculo_empresa",
            "viaticos",
            "motivo_cancelacion",
            "original",
            "elementos",
            "actividades",
            "devoluciones",
            "aprobacion_cliente",
            "autorizaciones",
            "acciones",
            "espera_aprobacion_cliente",
        ]

    def _usuario(self):
        return self.context["request"].user

    def get_elementos(self, o):
        return [
            {
                "id": e.id,
                "material": e.material_id,
                "codigo": e.material.codigo,
                "nombre": e.material.nombre,
                "unidad": e.material.unidad,
                "cantidad": str(e.cantidad),
                "observacion": e.observacion,
            }
            for e in o.elementos.select_related("material")
        ]

    def get_actividades(self, o):
        return list(o.actividades.values_list("descripcion", flat=True))

    def get_devoluciones(self, o):
        return [
            {"por_nombre": _nombre(d.por), "comentario": d.comentario, "fecha": d.fecha}
            for d in o.devoluciones.select_related("por")
        ]

    def get_aprobacion_cliente(self, o):
        a = getattr(o, "aprobacion_cliente", None)
        return {"marcada_por_nombre": _nombre(a.marcada_por), "fecha": a.fecha, "nota": a.nota} if a else None

    def get_autorizaciones(self, o):
        # La imagen de la firma solo la ven la líder, el director y el administrador (D1)
        ver = puede(self._usuario(), "solicitud.ver_firmas")
        return [
            {
                "tipo": a.tipo,
                "tipo_nombre": a.get_tipo_display(),
                "usuario_nombre": a.usuario_nombre or _nombre(a.usuario),  # con el que firmó (AUD-52)
                "fecha": a.fecha,
                **({"firma_url": f"/api/solicitudes/{o.pk}/firmas/{a.pk}/"} if ver else {}),
            }
            for a in o.autorizaciones.select_related("usuario")
        ]

    def get_acciones(self, o):
        return servicios.acciones(self._usuario(), o)

    def get_espera_aprobacion_cliente(self, o):
        return servicios.espera_cliente(o)  # la pantalla explica qué pasa al aprobar (AUD-114)
