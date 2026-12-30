import base64
import binascii
from io import BytesIO

from PIL import Image
from rest_framework import serializers

from .models import ItemRemisionPrototipo

MAX_FIRMA_BYTES = 600 * 1024
PNG = b"\x89PNG\r\n\x1a\n"
# El recuadro de la pantalla mide 210 px de alto y, a lo ancho, lo que haya; en una pantalla muy nítida se multiplica
# por 3 o 4. Con esto cabe de sobra lo que hace cualquier celular o computador
LADO_FIRMA = (10, 10_000)
PIXELES_FIRMA = 25_000_000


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
        # AUD-130: el comienzo del archivo no dice si llegó completo. Una firma cortada autorizaba la solicitud y
        # después su documento no salía. Las medidas se miran antes de abrir toda la imagen
        try:
            with Image.open(BytesIO(binario)) as img:
                ancho, alto = img.size
                medidas = min(ancho, alto) >= LADO_FIRMA[0] and max(ancho, alto) <= LADO_FIRMA[1]
                if medidas and ancho * alto <= PIXELES_FIRMA:
                    img.load()
                    return binario
        except Exception:  # noqa: BLE001  (según dónde venga el daño, cada pieza de la imagen falla distinto)
            raise serializers.ValidationError(
                "La firma llegó incompleta. Toca «Limpiar firma» y firma otra vez."
            ) from None
        raise serializers.ValidationError("La imagen de la firma no tiene un tamaño válido. Firma otra vez.")
