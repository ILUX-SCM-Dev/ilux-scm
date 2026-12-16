from django.urls import path

from . import api

urlpatterns = [path("paquete/", api.PaqueteView.as_view())]
