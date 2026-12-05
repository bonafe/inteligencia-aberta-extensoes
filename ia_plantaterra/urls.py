from django.urls import path

from . import views

app_name = "plantaterra"

urlpatterns = [
    path("", views.ProjetosView.as_view(), name="projetos"),
    path("plantios/", views.PlantiosView.as_view(), name="plantios"),
    path("plantios/<uuid:plantio_id>/", views.PlantioView.as_view(), name="plantio"),
    path("backups/<uuid:importacao_id>/", views.BaixarBackupView.as_view(), name="baixar_backup"),
]
