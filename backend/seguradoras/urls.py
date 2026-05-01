from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register(r"seguradora", views.SeguradoraViewSet, basename="seguradora")

urlpatterns = [
    path("importar/", views.ImportarSeguradorasView.as_view(), name="importar-seguradoras"),
    path("", include(router.urls)),
]
