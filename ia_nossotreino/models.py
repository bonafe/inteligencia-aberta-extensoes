"""Os registros do aplicativo (um por plano, entrada de histórico, avaliação, foto…) e o vínculo entre quem
acompanha (professor) e a pessoa acompanhada (aluno)."""

import uuid

from django.conf import settings
from django.db import models

from apps.extensoes.nucleo import Organization


class Registro(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="+")
    #: Quem enviou por último.
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    #: UUID que o aplicativo deu à pessoa que treina (não é um usuário do portal).
    aluno = models.UUIDField()
    aluno_nome = models.CharField(max_length=200)
    tipo = models.CharField(max_length=20)
    #: Identidade do registro dentro do aluno, dada pelo aplicativo.
    rid = models.CharField(max_length=200)
    #: Relógio do aplicativo (ms) na última mudança.
    atualizado_em = models.BigIntegerField()
    dados = models.JSONField()
    #: Fotos ficam no armazenamento; aqui só o caminho.
    arquivo = models.CharField(max_length=300, blank=True)
    classificacao = models.CharField(max_length=20)
    recebido_em = models.DateTimeField(auto_now_add=True)
    modificado_em = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "nossotreino_registro"
        constraints = [models.UniqueConstraint(fields=["tenant", "aluno", "tipo", "rid"], name="uniq_nt_registro")]
        indexes = [models.Index(fields=["modificado_em", "id"], name="idx_nt_cursor")]


class Vinculo(models.Model):
    """Quem acompanha convida; só depois de aceitar é que um vê os registros do outro **deste aluno**."""

    PENDENTE, ACEITO, ENCERRADO = "pendente", "aceito", "encerrado"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="+")
    professor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    convidado = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    aluno = models.UUIDField()
    aluno_nome = models.CharField(max_length=200)
    estado = models.CharField(max_length=10, default=PENDENTE)
    criado_em = models.DateTimeField(auto_now_add=True)
    modificado_em = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "nossotreino_vinculo"
        constraints = [models.UniqueConstraint(fields=["tenant", "aluno", "convidado"], name="uniq_nt_vinculo")]
