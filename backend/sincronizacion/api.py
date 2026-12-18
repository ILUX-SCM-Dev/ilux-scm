"""Paquete de datos para trabajar sin señal (#25, D11, docs/diseno/05-sin-conexion.md).

Una sola petición trae todo lo que el celular guarda en IndexedDB. Se pide al iniciar sesión, al volver la señal y
cuando llega un aviso de cambio. Solo lleva lo que el perfil puede ver.
"""

from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from catalogo.models import Material
from catalogo.serializers import MaterialCompactoSerializer
from configuracion.api import UnidadSerializer, datos_publicos
from configuracion.models import Empresa, Unidad
from proyectos.models import Cliente, Proyecto
from proyectos.serializers import ProyectoCompactoSerializer
from recepcion.api import paquete as paquete_recepcion
from remisiones.models import Empleado
from remisiones.serializers import EmpleadoSerializer


class PaqueteView(APIView):
    def get(self, request):
        return Response(
            {
                "generado": timezone.now(),
                "empresa": datos_publicos(Empresa.actual()),
                "unidades": UnidadSerializer(Unidad.objects.filter(activa=True), many=True).data,
                "catalogo": MaterialCompactoSerializer(
                    Material.objects.select_related("grupo").filter(activo=True), many=True
                ).data,
                # Solo los activos, con su cliente: al elegir el proyecto sin señal, el cliente se llena solo (#65)
                "proyectos": ProyectoCompactoSerializer(
                    Proyecto.objects.filter(archivado=False).select_related("cliente"), many=True
                ).data,
                "clientes": list(Cliente.objects.filter(archivado=False).values("id", "nombre")),
                # Receptores del prototipo (se van con #46)
                "empleados": EmpleadoSerializer(Empleado.objects.filter(activo=True), many=True).data,
                # Remisiones en camino para recibir sin señal (perfil Operativo, #48, D11)
                "remisiones": paquete_recepcion(request.user),
            }
        )
