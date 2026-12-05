from django.apps import AppConfig


class SaudeConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "ia_saude"
    label = "saude"
    verbose_name = "Saúde (resultados de exames)"
    #: Extensão de domínio (ADR 022): o núcleo lê o manifesto, não importa o app.
    extensao = "ia_saude.extensao.EXTENSAO"
