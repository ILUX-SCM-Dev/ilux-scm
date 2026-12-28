from rest_framework import serializers

from .models import Notificacion

# Texto que ve la persona. Sin datos sensibles: el detalle se pide a la API, que revisa permisos (D22)
TEXTOS = {
    "solicitud.enviada": "Nueva solicitud para revisar",
    "solicitud.devuelta": "Te devolvieron una solicitud para corregir",
    "solicitud.pendiente_autorizacion": "Solicitud pendiente de firma",
    "solicitud.autorizada": "Solicitud autorizada para almacén",
    "solicitud.cancelada": "Solicitud cancelada",
    "solicitud.en_despacho": "Almacén empezó a despachar tu solicitud",
    "solicitud.remisionada": "Solicitud remisionada completamente",
    "remision.generada": "Almacén generó una remisión de tu solicitud",
    "remision.despachada": "Una remisión de tu solicitud salió para la obra",
    "remision.modificada": "Almacén modificó una remisión de tu solicitud (versión nueva)",
    "remision.anulada": "Se anuló una remisión",
    "remision.pendiente_entrega": "Una remisión no llegó a la obra (pendiente de entrega)",
    # AUD-109: apunta a la remisión, no a la solicitud: ahí está «Despachar»
    "remision.sin_despachar": "En la obra quieren recibir una remisión que no está marcada como despachada",
    # #55
    "solicitud.cotizacion_aprobada": "El cliente aprobó la cotización",
    "remision.recibida": "Se recibió una remisión en la obra",
    "remision.recibida_novedades": "Se recibió una remisión con novedades",
    # #174: «solicitud.autorizada» (para almacén) le llega solo a Almacén; quien hizo la solicitud recibe este
    "solicitud.autorizada_solicitante": "Tu solicitud fue autorizada",
}


class NotificacionSerializer(serializers.ModelSerializer):
    texto = serializers.SerializerMethodField()
    numero = serializers.SerializerMethodField()

    class Meta:
        model = Notificacion
        fields = ["id", "tipo", "objeto_id", "texto", "numero", "creada", "leida_en"]

    def get_texto(self, o):
        return TEXTOS.get(o.tipo, o.tipo)

    def get_numero(self, o):
        return self.context.get("numeros", {}).get(o.objeto_id, "")
