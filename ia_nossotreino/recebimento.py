"""`POST /entrada/nossotreino.registros/`: um lote do que mudou no aplicativo.

Corpo: `{"formato": "nossotreino-registros", "formato_versao": 1, "registros": [ {aluno: {id, nome}, tipo, id,
atualizado_em, dados} ]}`. Idempotente pela identidade (aluno, tipo, id); nunca troca um dado mais novo por um
mais antigo. Nada é gravado se um registro do lote for inválido. O corpo recebido é guardado como veio.
"""

import base64
import binascii
import json
import uuid

from django.db import transaction

import apps.extensoes.nucleo as nucleo
from apps.extensoes.nucleo import BUCKET_ENTRADA, AuditLog, hash_ni

from .models import Registro

FORMATO, VERSAO = "nossotreino-registros", 1
MAXIMO_POR_LOTE = 200
#: Tipo → classificação. Corpo (medidas e fotos) é dado de saúde sensível.
NIVEL = {"plano": "restrito", "historico": "restrito", "exercicio": "restrito", "tipo_atividade": "restrito",
         "avaliacao": "confidencial", "foto": "confidencial"}


class LoteInvalido(ValueError):
    pass


def _ler(corpo: bytes) -> list[dict]:
    try:
        pacote = json.loads(corpo.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise LoteInvalido("o envio não é um JSON válido.") from None
    if not isinstance(pacote, dict) or pacote.get("formato") != FORMATO or pacote.get("formato_versao") != VERSAO:
        raise LoteInvalido("formato ou versão não aceitos.")
    registros = pacote.get("registros")
    if not isinstance(registros, list) or not 0 < len(registros) <= MAXIMO_POR_LOTE:
        raise LoteInvalido(f"envie de 1 a {MAXIMO_POR_LOTE} registros.")
    lidos = []
    for r in registros:
        try:
            aluno = uuid.UUID(str(r["aluno"]["id"]))
            nome, tipo, rid, quando, dados = r["aluno"]["nome"], r["tipo"], r["id"], r["atualizado_em"], r["dados"]
        except (KeyError, TypeError, ValueError):
            raise LoteInvalido("registro incompleto.") from None
        if (tipo not in NIVEL or not isinstance(rid, str) or not 0 < len(rid) <= 200 or not isinstance(nome, str)
                or not isinstance(dados, dict) or not isinstance(quando, int) or not 0 <= quando < 10**14):
            raise LoteInvalido("registro inválido.")
        foto = None
        if tipo == "foto":
            try:
                foto = base64.b64decode(dados["dadosBase64"], validate=True)
            except (KeyError, TypeError, binascii.Error):
                raise LoteInvalido("foto inválida.") from None
            if not foto.startswith((b"\xff\xd8\xff", b"\x89PNG", b"RIFF")):
                raise LoteInvalido("a foto não é uma imagem aceita.")
            dados = {k: v for k, v in dados.items() if k != "dadosBase64"}
        lidos.append({"aluno": aluno, "aluno_nome": nome[:200], "tipo": tipo, "rid": rid,
                      "atualizado_em": quando, "dados": dados, "foto": foto})
    return lidos


def receber(remetente, corpo: bytes) -> tuple[int, dict]:
    try:
        lidos = _ler(corpo)
    except LoteInvalido as erro:
        return 422, {"error": str(erro)}   # mensagens nossas; não repetem o conteúdo enviado
    org = remetente.organization
    marca = hash_ni(corpo).rsplit(";", 1)[-1]
    nucleo.gravar_blob(BUCKET_ENTRADA, f"nossotreino/{org.pk}/envios/{marca}.json", corpo, "application/json")
    resumo = {"novos": 0, "atualizados": 0, "iguais": 0, "mais_antigos": 0}
    with transaction.atomic():
        for r in lidos:
            foto = r.pop("foto")
            arquivo = ""
            if foto is not None:
                arquivo = f"nossotreino/{org.pk}/fotos/{hash_ni(foto).rsplit(';', 1)[-1]}"
                nucleo.gravar_blob(BUCKET_ENTRADA, arquivo, foto, str(r["dados"].get("tipoMime", "image/jpeg")))
            chave = {"tenant": org, "aluno": r.pop("aluno"), "tipo": r.pop("tipo"), "rid": r.pop("rid")}
            atual = Registro.objects.select_for_update().filter(**chave).first()
            if atual is None:
                Registro.objects.create(**chave, **r, arquivo=arquivo, usuario=remetente.user,
                                        classificacao=NIVEL[chave["tipo"]])
                resumo["novos"] += 1
            elif atual.dados == r["dados"] and atual.arquivo == arquivo and atual.aluno_nome == r["aluno_nome"]:
                resumo["iguais"] += 1
            elif r["atualizado_em"] < atual.atualizado_em:
                resumo["mais_antigos"] += 1
            else:
                for campo, valor in {**r, "arquivo": arquivo, "usuario": remetente.user}.items():
                    setattr(atual, campo, valor)
                atual.save()
                resumo["atualizados"] += 1
        AuditLog.objects.create(user=remetente.user, organization=org, operation="nossotreino.receber",
                                outcome="permitido", metadata={**resumo, "app": remetente.nome})
    return 200, {"resultado": resumo}
