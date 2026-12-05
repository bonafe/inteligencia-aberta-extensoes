from django.urls import path

from . import views_dominio

urlpatterns = [
    path("projetos/", views_dominio.projetos),
    path("projetos/<uuid:artifact_id>/", views_dominio.projeto),
]
