from django.apps import AppConfig


class NossoTreinoConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "ia_nossotreino"
    label = "nossotreino"
    verbose_name = "NossoTreino (treinos, medidas e fotos)"
    #: Extensão de domínio (ADR 022): o núcleo lê o manifesto, não importa o app.
    extensao = "ia_nossotreino.extensao.EXTENSAO"
