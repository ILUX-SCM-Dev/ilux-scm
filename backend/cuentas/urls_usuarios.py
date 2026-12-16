from django.urls import path

from . import api_usuarios as api

urlpatterns = [
    path("", api.UsuariosView.as_view()),
    path("<int:pk>/", api.UsuarioView.as_view()),
    path("<int:pk>/activar/", api.EstadoView.as_view(activo=True)),
    path("<int:pk>/desactivar/", api.EstadoView.as_view(activo=False)),
    path("<int:pk>/restablecer-clave/", api.RestablecerView.as_view()),
]
