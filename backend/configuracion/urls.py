from django.urls import path

from . import api

urlpatterns = [
    path("configuracion/", api.ConfiguracionView.as_view()),
    path("configuracion/publica/", api.PublicaView.as_view()),
    path("configuracion/logo/", api.LogoView.as_view()),
    path("consecutivos/", api.ConsecutivosView.as_view()),
    path("unidades/", api.UnidadesView.as_view()),
    path("unidades/<int:pk>/", api.UnidadView.as_view()),
]
