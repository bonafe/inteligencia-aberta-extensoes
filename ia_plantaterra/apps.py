from django.apps import AppConfig


class PlantaTerraConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "ia_plantaterra"
    label = "plantaterra"
    verbose_name = "PlantaTerra (propriedades, níveis e SAF)"
    #: Extensão de domínio (ADR 022): o núcleo lê o manifesto, não importa o app.
    extensao = "ia_plantaterra.extensao.EXTENSAO"
