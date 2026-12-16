from django.urls import path

from . import api

urlpatterns = [
    path("csrf/", api.CsrfView.as_view()),
    path("login/", api.LoginView.as_view()),
    path("logout/", api.LogoutView.as_view()),
    path("yo/", api.YoView.as_view()),
    path("cambiar-clave/", api.CambiarClaveView.as_view()),
]
