from django.urls import path

from . import api

urlpatterns = [
    path("notificaciones/", api.NotificacionesView.as_view()),
    path("notificaciones/leer/", api.LeerView.as_view()),
]
