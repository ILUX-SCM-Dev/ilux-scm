from django.urls import path

from . import api

urlpatterns = [
    path("bitacora/", api.BitacoraView.as_view()),
    path("bitacora/opciones/", api.OpcionesView.as_view()),
]
