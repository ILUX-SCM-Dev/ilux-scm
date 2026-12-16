from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("clientes", views.ClienteViewSet, basename="cliente")
router.register("proyectos", views.ProyectoViewSet, basename="proyecto")

urlpatterns = router.urls
