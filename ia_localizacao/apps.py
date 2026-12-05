from django.apps import AppConfig


class LocalizacaoConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "ia_localizacao"
    label = "localizacao"
    verbose_name = "Localização (trilha do telefone)"
    #: Extensão de domínio (ADR 022): o núcleo lê o manifesto, não importa o app.
    extensao = "ia_localizacao.extensao.EXTENSAO"
