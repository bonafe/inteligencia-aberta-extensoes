from django.apps import AppConfig


class GastosConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "ia_gastos"
    label = "financeiro"
    verbose_name = "Gastos (faturas e extratos)"
    #: Extensão de domínio (ADR 022): o núcleo lê o manifesto, não importa o app.
    extensao = "ia_gastos.extensao.EXTENSAO"
