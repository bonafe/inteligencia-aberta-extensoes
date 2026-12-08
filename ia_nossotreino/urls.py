from django.urls import path

from . import views

app_name = "nossotreino"

urlpatterns = [path("", views.PainelView.as_view(), name="painel")]
