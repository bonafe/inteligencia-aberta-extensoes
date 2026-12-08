"""`/nossotreino/`: o que a pessoa enviou, e os convites para acompanhar um aluno (ou ser acompanhado)."""

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db.models import Count, Max, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View

from apps.extensoes.nucleo import AuditLog, orgs_do_usuario

from .models import Registro, Vinculo


def _org(request):
    org = orgs_do_usuario(request.user).order_by("name").first()
    pedida = request.GET.get("organizacao")
    if pedida:
        org = next((o for o in orgs_do_usuario(request.user) if str(o.pk) == pedida), None)
    if org is None:
        raise Http404("Organização não encontrada.")
    return org


def _meus(request, org):
    """Só os alunos que **a própria pessoa** enviou: é sobre eles que ela pode convidar."""
    return (Registro.objects.filter(tenant=org, usuario=request.user).values("aluno")
            .annotate(nome=Max("aluno_nome"), total=Count("id"), ultimo=Max("modificado_em"),
                      corpo=Count("id", filter=Q(tipo__in=("avaliacao", "foto")))).order_by("nome"))


def _auditar(request, vinculo, operacao):
    AuditLog.objects.create(user=request.user, organization=vinculo.tenant, operation=f"nossotreino.vinculo.{operacao}",
                            outcome="permitido", metadata={"vinculo": str(vinculo.pk), "aluno": str(vinculo.aluno)})


class PainelView(View):
    def get(self, request):
        org = _org(request)
        return render(request, "nossotreino/painel.html", {
            "org": org, "alunos": _meus(request, org),
            "convites": Vinculo.objects.filter(convidado=request.user, estado=Vinculo.PENDENTE).select_related("professor"),
            "vinculos": Vinculo.objects.filter(Q(convidado=request.user) | Q(professor=request.user), estado=Vinculo.ACEITO)
            .select_related("professor", "convidado"),
            "enviados": Vinculo.objects.filter(professor=request.user, estado=Vinculo.PENDENTE).select_related("convidado")})

    def post(self, request):
        acao = request.POST.get("acao")
        if acao == "convidar":
            org = _org(request)
            aluno = next((a for a in _meus(request, org) if str(a["aluno"]) == request.POST.get("aluno")), None)
            if aluno is None:
                raise Http404
            pessoa = get_user_model().objects.filter(username=request.POST.get("usuario", "").strip(), is_active=True).first()
            if pessoa is not None and pessoa != request.user:
                vinculo, criado = Vinculo.objects.get_or_create(
                    tenant=org, aluno=aluno["aluno"], convidado=pessoa,
                    defaults={"professor": request.user, "aluno_nome": aluno["nome"]})
                if not criado and vinculo.estado == Vinculo.ENCERRADO:
                    vinculo.estado, vinculo.professor = Vinculo.PENDENTE, request.user
                    vinculo.save()
                _auditar(request, vinculo, "convidado")
            # Mesma resposta exista ou não o usuário: a tela não serve para descobrir quem tem conta.
            messages.success(request, "Convite registrado. Se esse usuário existir, ele aparece para ser aceito.")
        elif acao in ("aceitar", "recusar"):
            vinculo = get_object_or_404(Vinculo, pk=request.POST.get("vinculo"), convidado=request.user,
                                        estado=Vinculo.PENDENTE)
            vinculo.estado = Vinculo.ACEITO if acao == "aceitar" else Vinculo.ENCERRADO
            vinculo.save()
            _auditar(request, vinculo, "aceito" if acao == "aceitar" else "recusado")
        elif acao == "encerrar":
            vinculo = get_object_or_404(Vinculo.objects.filter(Q(convidado=request.user) | Q(professor=request.user)),
                                        pk=request.POST.get("vinculo"))
            vinculo.estado = Vinculo.ENCERRADO
            vinculo.save()
            _auditar(request, vinculo, "encerrado")
        return redirect("nossotreino:painel")
