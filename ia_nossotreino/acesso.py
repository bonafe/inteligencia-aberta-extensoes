"""O que uma pessoa pode ver: os registros da organização dela e, pelos vínculos **aceitos**, os de um aluno
específico do outro lado. Nada mais."""

from django.db.models import Q

from apps.extensoes.nucleo import orgs_do_usuario

from .models import Registro, Vinculo


def vinculos_vigentes(user):
    """Aceitos em que a pessoa é parte, descartando os de quem acompanha e já saiu da organização."""
    candidatos = Vinculo.objects.filter(Q(convidado=user) | Q(professor=user), estado=Vinculo.ACEITO) \
        .select_related("professor", "convidado", "tenant")
    return [v for v in candidatos
            if v.professor.is_active and v.convidado.is_active
            and orgs_do_usuario(v.professor).filter(pk=v.tenant_id).exists()]


def visiveis(user, organizacao):
    filtro = Q(tenant=organizacao)
    for v in vinculos_vigentes(user):
        if v.convidado_id == user.pk:        # sou o aluno: vejo o que quem me acompanha guardou deste aluno
            filtro |= Q(tenant=v.tenant, aluno=v.aluno)
        elif v.tenant_id == organizacao.pk:  # acompanho: vejo o que o aluno enviou deste aluno
            filtro |= Q(usuario=v.convidado, aluno=v.aluno)
    return Registro.objects.filter(filtro)
