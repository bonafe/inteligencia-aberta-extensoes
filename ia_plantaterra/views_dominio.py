"""Leitura para os componentes `ia-pt-*`: só o que é das organizações da pessoa; o resto é 404."""

from django.http import Http404, JsonResponse
from django.views.decorators.http import require_GET

from apps.extensoes.nucleo import artefatos_visiveis

from .importacao import PROJETO

LIMITE = 200


def _projetos(request):
    if not request.user.is_authenticated:
        raise Http404
    return artefatos_visiveis(request).filter(content__categoria=PROJETO)


def _entidade(artefato) -> dict:
    return {"id": str(artefato.pk), "label": artefato.content.get("nome", ""), "kind": PROJETO,
            "classification": artefato.classification_level}


@require_GET
def projetos(request):
    return JsonResponse({"results": [_entidade(a) for a in _projetos(request).order_by("content__nome")[:LIMITE]]})


@require_GET
def projeto(request, artifact_id):
    artefato = _projetos(request).filter(pk=artifact_id).first()
    if artefato is None:
        raise Http404
    return JsonResponse({**_entidade(artefato), "dados": artefato.content["dados"]})
