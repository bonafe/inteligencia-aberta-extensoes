"""Os arquivos de backup recebidos (guardados no Garage como chegaram) e o que se projeta deles: SAFs, linhas,
plantios e o histórico. A fonte é o arquivo; `reconstruir_plantaterra` refaz a projeção."""

import uuid
from datetime import datetime

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.extensoes.nucleo import Organization


class Importacao(models.Model):
    """Um arquivo recebido (um por conteúdo e organização). Nunca é apagada pela extensão."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="+")
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    blob_hash = models.CharField(max_length=100)
    caminho = models.CharField(max_length=300)
    tamanho = models.PositiveBigIntegerField()
    #: Quando o aplicativo exportou, em milissegundos (como vem no arquivo).
    exportado_em = models.BigIntegerField()
    #: Nomes dos projetos que o arquivo traz.
    projetos = models.JSONField(default=list)
    recebido_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "plantaterra_importacao"
        ordering = ["-exportado_em", "-recebido_em"]
        constraints = [models.UniqueConstraint(fields=["tenant", "blob_hash"], name="uniq_pt_importacao")]

    @property
    def exportado(self) -> datetime:
        return datetime.fromtimestamp(self.exportado_em / 1000, tz=timezone.get_current_timezone())


class DaOrganizacao(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="+")
    #: UUID que o aplicativo deu ao objeto.
    id_origem = models.CharField(max_length=80)

    class Meta:
        abstract = True


class Saf(DaOrganizacao):
    projeto_origem = models.CharField(max_length=80)
    projeto_nome = models.CharField(max_length=200)
    nome = models.CharField(max_length=200)

    class Meta:
        db_table = "plantaterra_saf"
        constraints = [models.UniqueConstraint(fields=["tenant", "id_origem"], name="uniq_pt_saf")]


class Linha(DaOrganizacao):
    saf = models.ForeignKey(Saf, on_delete=models.CASCADE, related_name="linhas")
    numero = models.IntegerField(null=True, blank=True)
    nome = models.CharField(max_length=200)
    geometria = models.JSONField(default=list)

    class Meta:
        db_table = "plantaterra_linha"
        constraints = [models.UniqueConstraint(fields=["tenant", "id_origem"], name="uniq_pt_linha")]


class Plantio(DaOrganizacao):
    """Um registro de plantio num metro de uma linha (pode ser várias mudas ou sementes), não um indivíduo."""

    class Situacao(models.TextChoices):
        PRESENTE = "presente", "No último backup"
        AUSENTE = "ausente", "Sumiu do backup"

    linha = models.ForeignKey(Linha, on_delete=models.CASCADE, related_name="plantios")
    metro = models.IntegerField()
    lat = models.FloatField(null=True, blank=True)
    lon = models.FloatField(null=True, blank=True)
    especie = models.CharField(max_length=200)
    especie_origem = models.CharField(max_length=80, blank=True)
    quantidade = models.FloatField(null=True, blank=True)
    sementes = models.FloatField(null=True, blank=True)
    observacao = models.TextField(blank=True)
    data_plantio = models.DateField(null=True, blank=True)
    situacao = models.CharField(max_length=10, choices=Situacao.choices, default=Situacao.PRESENTE)

    class Meta:
        db_table = "plantaterra_plantio"
        ordering = ["linha__saf__nome", "linha__numero", "metro", "especie"]
        constraints = [models.UniqueConstraint(fields=["tenant", "id_origem"], name="uniq_pt_plantio")]


class EventoPlantio(models.Model):
    """Uma entrada da linha do tempo. As de origem `backup` são projeção (a reconstrução as refaz): a data
    é a da exportação, não a do campo, e `sumiu` não significa que a planta morreu."""

    class Tipo(models.TextChoices):
        APARECEU = "apareceu", "Apareceu"
        ALTERADO = "alterado", "Alterado"
        SUMIU = "sumiu", "Sumiu do backup"

    class Origem(models.TextChoices):
        BACKUP = "backup", "Backup"
        PESSOA = "pessoa", "Anotado por uma pessoa"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    plantio = models.ForeignKey(Plantio, on_delete=models.CASCADE, related_name="eventos")
    tipo = models.CharField(max_length=20, choices=Tipo.choices)
    origem = models.CharField(max_length=10, choices=Origem.choices)
    quando = models.DateTimeField()
    antes = models.JSONField(default=dict)
    depois = models.JSONField(default=dict)

    class Meta:
        db_table = "plantaterra_evento"
        ordering = ["quando"]
