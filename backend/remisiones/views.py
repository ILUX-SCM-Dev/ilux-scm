from datetime import timedelta

from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from auditoria.models import Registro
from auditoria.servicios import registrar
from catalogo.models import Material
from cuentas.permisos import Puede

from .models import Devolucion, ItemRemisionPrototipo, RemisionPrototipo
from .serializers import ItemSerializer
from .services.excel import excel_herramientas

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


# Retiro del prototipo (#46): la remisión vieja (escaneo y firma en el celular de almacén), sus receptores (Empleado)
# y la verificación pública del QR se quitaron. La remisión nueva vive en api_despacho.py y la recepción en la app
# recepcion. Herramientas, devoluciones y el resumen son de la fase 2: el código se conserva, la app no los muestra.


# ---------------- Herramientas y equipos ----------------------------------------------------


def items_pendientes():
    return (
        ItemRemisionPrototipo.objects.filter(
            remision__estado=RemisionPrototipo.Estado.FIRMADA,
            material__tipo__in=[Material.Tipo.HERRAMIENTA, Material.Tipo.EQUIPO],
            devolucion__isnull=True,
        )
        .select_related("material", "remision__proyecto", "remision__recibida_por")
        .order_by("devolver_antes_de", "remision__firmada_en")
    )


class HerramientasPendientesView(APIView):
    permission_classes = [Puede("remision.ver_todas")]

    def get(self, request):
        hoy = timezone.localdate()
        data = []
        for it in items_pendientes():
            r = it.remision
            data.append(
                {
                    **ItemSerializer(it).data,
                    "remision_id": str(r.id),
                    "remision_numero": r.numero_formato,
                    "proyecto_nombre": r.proyecto.nombre,
                    "recibida_por_nombre": r.recibida_por.nombre,
                    "firmada_en": r.firmada_en,
                    "vencida": bool(it.devolver_antes_de and it.devolver_antes_de < hoy),
                }
            )
        return Response(data)


class HerramientasPendientesExcelView(APIView):
    permission_classes = [Puede("remision.ver_todas")]

    def get(self, request):
        resp = HttpResponse(excel_herramientas(items_pendientes()), content_type=XLSX)
        resp["Content-Disposition"] = 'attachment; filename="Herramientas_entregadas.xlsx"'
        return resp


class DevolverItemView(APIView):
    permission_classes = [Puede("herramientas.devolver")]

    @transaction.atomic
    def post(self, request, pk):
        item = ItemRemisionPrototipo.objects.select_related("material", "remision").filter(pk=pk).first()
        if not item:
            raise NotFound("Ítem no encontrado.")
        if item.remision.estado != RemisionPrototipo.Estado.FIRMADA:
            raise ValidationError("Solo se registran devoluciones de remisiones firmadas.")
        if item.material.tipo == Material.Tipo.MATERIAL:
            raise ValidationError("Los materiales consumibles no se devuelven; solo herramientas y equipos.")
        if hasattr(item, "devolucion"):
            raise ValidationError("Este ítem ya fue devuelto.")
        dev = Devolucion.objects.create(
            item=item, recibida_por=request.user, observacion=(request.data.get("observacion") or "")[:255]
        )
        registrar(Registro.Accion.DEVOLVER, objeto=dev, detalle=dev.observacion, request=request)
        return Response({"ok": True}, status=status.HTTP_201_CREATED)


# ---------------- Resumen (fase 2: la app no lo muestra) -------------------------------------


@api_view(["GET"])
@permission_classes([Puede("reportes.ver")])
def resumen(request):
    ahora = timezone.now()
    hoy = timezone.localdate()
    firmadas = RemisionPrototipo.objects.filter(estado=RemisionPrototipo.Estado.FIRMADA).count()
    borradores = RemisionPrototipo.objects.filter(estado=RemisionPrototipo.Estado.BORRADOR)
    pendientes = list(items_pendientes())
    total_proc = firmadas + borradores.count()
    return Response(
        {
            "firmadas_hoy": RemisionPrototipo.objects.filter(
                estado=RemisionPrototipo.Estado.FIRMADA, firmada_en__date=hoy
            ).count(),
            "firmadas_total": firmadas,
            "borradores": borradores.count(),
            "borradores_antiguos": borradores.filter(creada_en__lt=ahora - timedelta(hours=24)).count(),
            "anuladas": RemisionPrototipo.objects.filter(estado=RemisionPrototipo.Estado.ANULADA).count(),
            "porcentaje_firmadas": round(100 * firmadas / total_proc, 1) if total_proc else None,
            "herramientas_pendientes": len(pendientes),
            "herramientas_vencidas": sum(1 for i in pendientes if i.devolver_antes_de and i.devolver_antes_de < hoy),
        }
    )
