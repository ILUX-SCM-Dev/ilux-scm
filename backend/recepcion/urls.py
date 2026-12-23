from django.urls import path

from . import api

urlpatterns = [
    path("recepciones/", api.RecepcionesView.as_view()),
    path("recepciones/remision/<str:token>/", api.RemisionDelQrView.as_view()),
    path("recepciones/<uuid:pk>/pdf/", api.SoporteView.as_view()),
    path("recepciones/<uuid:pk>/excel/", api.SoporteExcelView.as_view()),
]
