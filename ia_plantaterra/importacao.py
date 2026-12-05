"""Backup do PlantaTerra (`plantaterra-backup`, versão 1) → artefatos.

Vira artefato o que a pessoa nomeia e guarda: cada **projeto** (a propriedade inteira: perímetros,
estações e leituras, SAFs, linhas, plantas e contexto) e cada **ficha de espécie** usada por eles.
As partes internas ficam dentro do projeto, com os UUIDs do aplicativo. O arquivo recebido é guardado
como veio.

Reimportar atualiza pelo ID de origem. Vale o arquivo exportado por último (`exportado_em`): o
aplicativo não marca a hora em toda mudança (apagar uma planta não altera o projeto).
"""

import json

from django.db import transaction

from apps.extensoes.nucleo import BUCKET_ENTRADA, Artifact, AuditLog, hash_ni
import apps.extensoes.nucleo as nucleo

from .models import Importacao
from .projecao import reconstruir

FORMATO, VERSAO = "plantaterra-backup", 1
PROJETO, ESPECIE = "plantaterra.projeto", "plantaterra.especie"
TAMANHO_MAXIMO = 60 * 1024 * 1024
_NIVEIS = ("publico", "interno", "restrito", "confidencial")


class ArquivoInvalido(ValueError):
    pass


def ler(dados: bytes) -> dict:
    """O pacote validado, ou `ArquivoInvalido`. Nada é gravado antes de o arquivo inteiro passar."""
    if len(dados) > TAMANHO_MAXIMO:
        raise ArquivoInvalido("arquivo grande demais (limite de 60 MB).")
    try:
        pacote = json.loads(dados.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise ArquivoInvalido("o arquivo não é um JSON válido.") from None
    if not isinstance(pacote, dict) or pacote.get("formato") != FORMATO:
        raise ArquivoInvalido("o arquivo não é um backup do PlantaTerra.")
    if pacote.get("formato_versao") != VERSAO:
        raise ArquivoInvalido(f"versão de backup não suportada: {pacote.get('formato_versao')!r}.")
    quando = pacote.get("exportado_em")
    if not isinstance(quando, (int, float)) or not 0 <= quando < 10**14:
        raise ArquivoInvalido("o backup não diz quando foi exportado.")
    projetos, especies = pacote.get("projetos"), pacote.get("especies") or []
    if not isinstance(projetos, list) or not isinstance(especies, list):
        raise ArquivoInvalido("o backup não tem a lista de projetos.")
    for entrada in projetos:
        projeto = entrada.get("projeto") if isinstance(entrada, dict) else None
        if not isinstance(projeto, dict) or not isinstance(projeto.get("id"), str) or not isinstance(projeto.get("nome"), str):
            raise ArquivoInvalido("o arquivo tem um projeto inválido.")
    for especie in especies:
        if not isinstance(especie, dict) or not isinstance(especie.get("id"), str):
            raise ArquivoInvalido("o arquivo tem uma espécie inválida.")
    return pacote


def _nome_especie(registro: dict) -> str:
    ficha = registro.get("ficha") or {}
    populares = registro.get("p") or []
    return str(ficha.get("nome_popular") or (populares[0] if populares else None) or registro.get("c") or "espécie")


def _gravar(organizacao, usuario, *, categoria, id_origem, nome, dados, nivel, pacote, blob) -> str:
    marca = hash_ni(json.dumps(dados, sort_keys=True, ensure_ascii=False).encode())
    atual = Artifact.objects.select_for_update().filter(
        tenant=organizacao, artifact_type=Artifact.Type.FILE,
        content__categoria=categoria, content__id_origem=id_origem).first()
    if atual is not None:
        if atual.blob_hash == marca:
            return "iguais"
        if pacote["exportado_em"] < atual.content.get("exportado_em", 0):
            return "mais_antigos"
    content = {**(atual.content if atual else {}),
               "categoria": categoria, "id_origem": id_origem, "nome": nome, "formato_versao": VERSAO,
               "exportado_em": pacote["exportado_em"], "arquivo": blob, "dados": dados}
    if atual is None:
        artefato = Artifact.objects.create(
            tenant=organizacao, artifact_type=Artifact.Type.FILE, content=content, classification_level=nivel,
            classified_by=usuario, info_type=Artifact.InfoType.FACT, blob_hash=marca,
            sources=[{"origem": "PlantaTerra (backup importado)"}])
        resultado = "novos"
    else:
        # A classificação que alguém subiu não volta a descer por uma reimportação.
        artefato, resultado = atual, "atualizados"
        artefato.content, artefato.blob_hash = content, marca
        artefato.save(update_fields=["content", "blob_hash", "updated_at"])
    AuditLog.objects.create(artifact=artefato, user=usuario, organization=organizacao,
                            operation="plantaterra.importar", outcome="permitido", reason=resultado)
    return resultado


def importar(organizacao, usuario, dados: bytes, nivel: str = "restrito") -> dict:
    """Importa o backup. `nivel` é o dos projetos e nunca fica abaixo de `restrito`."""
    pacote = ler(dados)
    nivel = max(nivel, "restrito", key=_NIVEIS.index)
    marca = hash_ni(dados)
    blob = f"plantaterra/{organizacao.pk}/{marca.rsplit(';', 1)[-1]}.json"
    nucleo.gravar_blob(BUCKET_ENTRADA, blob, dados, "application/json")
    resumo = {"projetos": {}, "especies": {}}
    with transaction.atomic():
        Importacao.objects.get_or_create(tenant=organizacao, blob_hash=marca, defaults={
            "usuario": usuario, "caminho": blob, "tamanho": len(dados), "exportado_em": int(pacote["exportado_em"]),
            "projetos": [e["projeto"]["nome"] for e in pacote["projetos"]]})
        for registro in pacote.get("especies") or []:
            r = _gravar(organizacao, usuario, categoria=ESPECIE, id_origem=registro["id"], nome=_nome_especie(registro),
                        dados=registro, nivel="interno", pacote=pacote, blob=blob)
            resumo["especies"][r] = resumo["especies"].get(r, 0) + 1
        for entrada in pacote["projetos"]:
            r = _gravar(organizacao, usuario, categoria=PROJETO, id_origem=entrada["projeto"]["id"],
                        nome=entrada["projeto"]["nome"], dados=entrada, nivel=nivel, pacote=pacote, blob=blob)
            resumo["projetos"][r] = resumo["projetos"].get(r, 0) + 1
        reconstruir(organizacao)
    return resumo
