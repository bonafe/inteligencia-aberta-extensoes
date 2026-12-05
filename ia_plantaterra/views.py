"""`/plantaterra/`: os projetos da organização e a importação do backup do aplicativo (dono/administrador)."""

from django.contrib import messages
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View

import apps.extensoes.nucleo as nucleo
from apps.extensoes.nucleo import BUCKET_ENTRADA, Artifact, AuditLog, eh_admin, exige_admin, orgs_do_usuario

from . import importacao
from .models import Importacao, Linha, Plantio


def _org(request):
    orgs = orgs_do_usuario(request.user).order_by("name")
    pedida = request.GET.get("organizacao")
    org = next((o for o in orgs if str(o.pk) == pedida), None) if pedida else orgs.first()
    if org is None:
        raise Http404("Organização não encontrada.")
    return org


class ProjetosView(View):
    def get(self, request):
        org = _org(request)
        projetos = Artifact.objects.filter(tenant=org, content__categoria=importacao.PROJETO).order_by("content__nome")
        especies = Artifact.objects.filter(tenant=org, content__categoria=importacao.ESPECIE).count()
        pode_importar = eh_admin(request.user, org)
        return render(request, "plantaterra/projetos.html", {
            "backups": Importacao.objects.filter(tenant=org) if pode_importar else [],
            "org": org, "organizacoes": list(orgs_do_usuario(request.user).order_by("name")),
            "projetos": projetos, "especies": especies, "pode_importar": pode_importar})

    def post(self, request):
        org = _org(request)
        exige_admin(request.user, org)
        arquivo = request.FILES.get("arquivo")
        try:
            if arquivo is None:
                raise importacao.ArquivoInvalido("escolha o arquivo de backup.")
            if arquivo.size > importacao.TAMANHO_MAXIMO:
                raise importacao.ArquivoInvalido("arquivo grande demais (limite de 60 MB).")
            resumo = importacao.importar(org, request.user, arquivo.read())
        except importacao.ArquivoInvalido as erro:
            messages.error(request, f"Não importado: {erro}")
        else:
            partes = [f"{n} {tipo} {estado.replace('_', ' ')}"
                      for tipo, estados in (("projeto(s)", resumo["projetos"]), ("espécie(s)", resumo["especies"]))
                      for estado, n in estados.items()]
            messages.success(request, "Importado: " + (", ".join(partes) or "nada novo") + ".")
        return redirect(request.get_full_path())


class BaixarBackupView(View):
    """O arquivo como chegou. Leva a propriedade inteira: só dono/administrador, e fica auditado."""

    def get(self, request, importacao_id):
        if not request.user.is_authenticated:
            raise Http404
        item = get_object_or_404(Importacao, pk=importacao_id, tenant__in=orgs_do_usuario(request.user))
        exige_admin(request.user, item.tenant)
        dados = nucleo.ler_blob(BUCKET_ENTRADA, item.caminho)
        AuditLog.objects.create(user=request.user, organization=item.tenant, operation="plantaterra.baixar_backup",
                                outcome="permitido", metadata={"importacao": str(item.pk), "blob_hash": item.blob_hash})
        resposta = HttpResponse(dados, content_type="application/json")
        resposta["Content-Disposition"] = f'attachment; filename="plantaterra-{item.exportado:%Y-%m-%d-%H%M}.json"'
        return resposta


class PlantiosView(View):
    LIMITE = 500

    def get(self, request):
        org = _org(request)
        plantios = Plantio.objects.filter(tenant=org).select_related("linha__saf")
        especie, saf, linha = (request.GET.get(c, "").strip() for c in ("especie", "saf", "linha"))
        if especie:
            plantios = plantios.filter(especie__icontains=especie)
        if saf:
            plantios = plantios.filter(linha__saf__id_origem=saf)
        if linha.lstrip("-").isdigit():
            plantios = plantios.filter(linha__numero=int(linha))
        safs = sorted({(x.saf.id_origem, f"{x.saf.projeto_nome} — {x.saf.nome}")
                       for x in Linha.objects.filter(tenant=org).select_related("saf")}, key=lambda s: s[1])
        return render(request, "plantaterra/plantios.html", {
            "org": org, "plantios": plantios[:self.LIMITE], "total": plantios.count(), "limite": self.LIMITE,
            "safs": safs, "especie": especie, "saf": saf, "linha": linha})


class PlantioView(View):
    def get(self, request, plantio_id):
        if not request.user.is_authenticated:
            raise Http404
        plantio = get_object_or_404(Plantio.objects.select_related("linha__saf"), pk=plantio_id,
                                    tenant__in=orgs_do_usuario(request.user))
        return render(request, "plantaterra/plantio.html", {"plantio": plantio, "eventos": plantio.eventos.all()})
