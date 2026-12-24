"""Paquete de datos para trabajar sin señal (#25, D11, docs/diseno/05-sin-conexion.md).

Una sola petición trae todo lo que el celular guarda en IndexedDB. Se pide al iniciar sesión, al volver la señal y
cuando llega un aviso de cambio. Solo lleva lo que el perfil puede ver.

El catálogo es casi todo el peso y cambia poco: el celular manda la huella del que tiene (`?catalogo=`) y, si es la
misma, `catalogo` llega en null y se queda con el suyo (AUD-81).
"""

from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from catalogo.serializers import catalogo_compacto, huella_catalogo
from configuracion.api import UnidadSerializer, datos_publicos
from configuracion.models import Empresa, Unidad
from proyectos.models import Cliente, Proyecto
from proyectos.serializers import ProyectoCompactoSerializer
from recepcion.api import paquete as paquete_recepcion


class PaqueteView(APIView):
    def get(self, request):
        # Primero la huella y después las filas: si algo cambia en medio, la próxima vez baja completo
        huella = huella_catalogo()
        return Response(
            {
                "generado": timezone.now(),
                "empresa": datos_publicos(Empresa.actual()),
                "unidades": UnidadSerializer(Unidad.objects.filter(activa=True), many=True).data,
                "catalogo_huella": huella,
                "catalogo": None if request.query_params.get("catalogo") == huella else catalogo_compacto(),
                # Solo los activos, con su cliente: al elegir el proyecto sin señal, el cliente se llena solo (#65)
                "proyectos": ProyectoCompactoSerializer(
                    Proyecto.objects.filter(archivado=False).select_related("cliente"), many=True
                ).data,
                "clientes": list(Cliente.objects.filter(archivado=False).values("id", "nombre")),
                # Remisiones en camino para recibir sin señal (perfil Operativo, #48, D11)
                "remisiones": paquete_recepcion(request.user),
            }
        )
