from django.urls import path

from . import api

urlpatterns = [path("exportar/", api.ExportarView.as_view())]
