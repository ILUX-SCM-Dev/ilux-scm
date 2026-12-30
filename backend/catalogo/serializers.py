import hashlib

from django.db.models import StringAgg, TextField, Value
from django.db.models.functions import MD5, Cast, Concat
from rest_framework import serializers
from rest_framework.validators import UniqueValidator

from configuracion.models import unidades

from .models import Grupo, Material


class MaterialSerializer(serializers.ModelSerializer):
    grupo = serializers.CharField(source="grupo.nombre", read_only=True)
    grupo_nombre = serializers.CharField(write_only=True, required=False, max_length=80)
    admite_decimales = serializers.BooleanField(read_only=True)

    class Meta:
        model = Material
        fields = ["id", "codigo", "nombre", "grupo", "grupo_nombre", "unidad", "tipo", "activo", "admite_decimales"]
        # La misma regla del modelo con un mensaje claro: el de Django dice «un/a material con este/a codigo» (AUD-124)
        extra_kwargs = {
            "codigo": {
                "validators": [UniqueValidator(Material.objects.all(), message="Ya existe un elemento con ese código.")]
            }
        }

    def validate_codigo(self, v):
        return v.strip()

    def validate_unidad(self, v):
        v = v.strip().upper()
        if not unidades().get(v, {}).get("activa"):
            raise serializers.ValidationError(
                "Esa unidad no existe o está desactivada. Se crean en Gestión › Unidades. "
                "Si no ves esa pestaña, pídesela al administrador."
            )
        return v

    def validate_nombre(self, v):
        return v.strip().upper()

    def create(self, validated):
        nombre_grupo = validated.pop("grupo_nombre", "").strip().upper() or "VARIOS"
        grupo, _ = Grupo.objects.get_or_create(nombre=nombre_grupo)
        return Material.objects.create(grupo=grupo, **validated)

    def update(self, instance, validated):
        nombre_grupo = validated.pop("grupo_nombre", "").strip().upper()
        if nombre_grupo:
            instance.grupo, _ = Grupo.objects.get_or_create(nombre=nombre_grupo)
        for k, v in validated.items():
            setattr(instance, k, v)
        instance.save()
        return instance


COMPACTO = ("id", "codigo", "nombre", "grupo__nombre", "unidad", "tipo")


def catalogo_compacto():
    """El catálogo activo completo, para guardarlo en el dispositivo (modo sin conexión).

    Son miles de filas y se pide mucho: se arma directo de la consulta, sin un objeto ni un serializer por fila
    (AUD-73)."""
    decimales = {c: u["admite_decimales"] for c, u in unidades().items()}
    return [
        {
            "id": pk,
            "codigo": codigo,
            "nombre": nombre,
            "grupo": grupo,
            "unidad": unidad,
            "tipo": tipo,
            "admite_decimales": decimales.get(unidad, False),
        }
        for pk, codigo, nombre, grupo, unidad, tipo in Material.objects.filter(activo=True).values_list(*COMPACTO)
    ]


def huella_catalogo():
    """Cambia cuando cambia algo de lo que lleva `catalogo_compacto`, venga de donde venga (la app, el importador o la
    consola). Con ella el celular baja el catálogo solo si cambió (AUD-81). La calcula PostgreSQL: es más barato que
    traer miles de filas."""
    partes = [x for c in COMPACTO for x in (Cast(c, TextField()), Value("\x1f", TextField()))]
    filas = MD5(StringAgg(Concat(*partes), Value("\x1e", TextField()), order_by="id"))
    materiales = Material.objects.filter(activo=True).order_by().aggregate(h=filas)["h"]
    decimales = sorted((c, u["admite_decimales"]) for c, u in unidades().items())
    return hashlib.sha256(repr((COMPACTO, materiales, decimales)).encode()).hexdigest()[:24]


class GrupoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Grupo
        fields = ["id", "nombre"]
