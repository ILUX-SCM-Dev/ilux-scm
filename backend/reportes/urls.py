from django.urls import path

from . import api, api_tablero

urlpatterns = [
    path("exportar/", api.ExportarView.as_view()),
    path("reportes/consolidado/", api.ConsolidadoView.as_view()),
    path("tablero/", api_tablero.TableroView.as_view()),
    path("reportes/personas/", api.PersonasView.as_view()),
]
