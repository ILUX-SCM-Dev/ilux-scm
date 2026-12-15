from django.urls import path

from .consumers import AvisosConsumer

websocket_urlpatterns = [
    path("ws/avisos/", AvisosConsumer.as_asgi()),
]
