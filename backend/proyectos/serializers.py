from rest_framework import serializers
from rest_framework.validators import UniqueValidator

from .models import Cliente, Proyecto

CLIENTE_REPETIDO = "Ya existe un cliente con ese nombre."


class ClienteSerializer(serializers.ModelSerializer):
    proyectos_activos = serializers.SerializerMethodField()

    class Meta:
        model = Cliente
        fields = ["id", "nombre", "nit", "archivado", "proyectos_activos", "version"]
        read_only_fields = ["version"]
        # El mismo mensaje de `validate_nombre`: el de Django dice «un/a cliente con este/a nombre» (AUD-124)
        extra_kwargs = {"nombre": {"validators": [UniqueValidator(Cliente.objects.all(), message=CLIENTE_REPETIDO)]}}

    def get_proyectos_activos(self, obj):
        n = getattr(obj, "n_activos", None)
        return n if n is not None else obj.proyectos.filter(archivado=False).count()

    def validate_nombre(self, v):
        v = " ".join(v.split())
        qs = Cliente.objects.filter(nombre__iexact=v)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError(CLIENTE_REPETIDO)
        return v

    def validate_nit(self, v):
        return v.strip()


class ProyectoSerializer(serializers.ModelSerializer):
    cliente_nombre = serializers.CharField(source="cliente.nombre", read_only=True)
    activo = serializers.BooleanField(read_only=True)  # compatibilidad con el prototipo
    creado_por_nombre = serializers.SerializerMethodField()

    class Meta:
        model = Proyecto
        fields = [
            "id",
            "nombre",
            "codigo",
            "cliente",
            "cliente_nombre",
            "archivado",
            "activo",
            "creado_por_nombre",
            "creado_en",
            "version",
        ]
        read_only_fields = ["creado_en", "version"]
        validators = []  # la unicidad se revisa abajo con mensajes claros

    def get_creado_por_nombre(self, obj):
        u = obj.creado_por
        return (u.get_full_name() or u.username) if u else ""

    def validate_nombre(self, v):
        return " ".join(v.split())

    def validate_codigo(self, v):
        return v.strip()

    def validate(self, data):
        nombre = data.get("nombre", getattr(self.instance, "nombre", None))
        cliente = data.get("cliente", getattr(self.instance, "cliente", None))
        codigo = data.get("codigo", getattr(self.instance, "codigo", ""))
        otros = Proyecto.objects.exclude(pk=self.instance.pk) if self.instance else Proyecto.objects.all()
        errores = {}
        if nombre and cliente and otros.filter(cliente=cliente, nombre__iexact=nombre).exists():
            errores["nombre"] = ["Este cliente ya tiene un proyecto con ese nombre."]
        if codigo and otros.filter(codigo__iexact=codigo).exists():
            errores["codigo"] = ["Ya existe un proyecto con ese número."]
        if errores:
            raise serializers.ValidationError(errores)
        return data


class ProyectoCompactoSerializer(serializers.ModelSerializer):
    """Lo que va al celular para elegir proyecto sin señal: al elegirlo, el cliente se llena solo."""

    cliente_nombre = serializers.CharField(source="cliente.nombre", read_only=True)

    class Meta:
        model = Proyecto
        fields = ["id", "nombre", "codigo", "cliente", "cliente_nombre"]
