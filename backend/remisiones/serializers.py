import base64
import binascii

from rest_framework import serializers

from .models import ItemRemisionPrototipo

MAX_FIRMA_BYTES = 600 * 1024
PNG = b"\x89PNG\r\n\x1a\n"


class ItemSerializer(serializers.ModelSerializer):
    codigo = serializers.CharField(source="material.codigo")
    nombre = serializers.CharField(source="material.nombre")
    unidad = serializers.CharField(source="material.unidad")
    tipo = serializers.CharField(source="material.tipo")
    admite_decimales = serializers.BooleanField(source="material.admite_decimales")
    devuelto = serializers.SerializerMethodField()
    devuelto_en = serializers.SerializerMethodField()

    class Meta:
        model = ItemRemisionPrototipo
        fields = [
            "id",
            "material",
            "codigo",
            "nombre",
            "unidad",
            "tipo",
            "admite_decimales",
            "cantidad",
            "observacion",
            "devolver_antes_de",
            "devuelto",
            "devuelto_en",
        ]

    def get_devuelto(self, obj):
        return hasattr(obj, "devolucion")

    def get_devuelto_en(self, obj):
        return obj.devolucion.devuelta_en if hasattr(obj, "devolucion") else None


# ---- Entrada para guardar / firmar ----------------------------------------------------------


class FirmaEntradaSerializer(serializers.Serializer):
    imagen = serializers.CharField()  # data URL (PNG en base64) generada por signature_pad
    nombre = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    cedula = serializers.CharField(max_length=20, required=False, allow_blank=True, default="")

    def validate_imagen(self, valor):
        if "," in valor and valor.strip().startswith("data:"):
            valor = valor.split(",", 1)[1]
        try:
            binario = base64.b64decode(valor, validate=True)
        except (binascii.Error, ValueError):
            raise serializers.ValidationError("La firma no es una imagen válida.") from None
        if not binario.startswith(PNG):
            raise serializers.ValidationError("La firma debe ser una imagen PNG.")
        if len(binario) > MAX_FIRMA_BYTES:
            raise serializers.ValidationError("La imagen de la firma es demasiado grande.")
        return binario
