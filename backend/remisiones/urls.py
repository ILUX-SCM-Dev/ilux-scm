from django.urls import path
from rest_framework.routers import DefaultRouter

from . import api_despacho, views

router = DefaultRouter()
router.register("despachos", api_despacho.DespachoViewSet, basename="despacho")  # remisión nueva (#40)

urlpatterns = [
    # Fase 2 (#46): se conservan, la app no los muestra
    path("resumen/", views.resumen),
    path("herramientas/pendientes/", views.HerramientasPendientesView.as_view()),
    path("herramientas/pendientes/excel/", views.HerramientasPendientesExcelView.as_view()),
    path("items/<int:pk>/devolver/", views.DevolverItemView.as_view()),
] + router.urls
