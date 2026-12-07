"""Envio de **um projeto por vez** do PlantaTerra pela porta de entrada do núcleo (ADR 030).

A pessoa escolhe, no aplicativo, qual projeto (propriedade) mandar. O corpo é o mesmo `plantaterra-backup`
(versão 1) que o aplicativo já exporta, mas com **exatamente um projeto** e só as fichas de espécie que as
plantas dele usam: assim o envio é do tamanho do que a pessoa escolheu, e o servidor recusa o que não
for isso, sem confiar que o aplicativo se limitou. A gravação é a do backup (`importacao.importar`):
idempotente, pelo ID de origem, e nunca troca um dado mais novo por um mais antigo.
"""

from . import importacao
from .projecao import _ler_plantios


def _especies_usadas(entrada: dict) -> set[str]:
    return {str(p["especie_id"]) for _saf, _linha, p in _ler_plantios(entrada) if p.get("especie_id")}


def receber(remetente, corpo: bytes) -> tuple[int, dict]:
    try:
        pacote = importacao.ler(corpo)
        if len(pacote["projetos"]) != 1:
            raise importacao.ArquivoInvalido("envie um projeto por vez.")
        entrada = pacote["projetos"][0]
        sobra = {e["id"] for e in pacote.get("especies") or []} - _especies_usadas(entrada)
        if sobra:
            raise importacao.ArquivoInvalido("o envio traz fichas de espécie que o projeto não usa.")
    except importacao.ArquivoInvalido as erro:
        return 422, {"error": str(erro)}   # as mensagens são nossas; não repetem o conteúdo enviado
    resumo = importacao.importar(remetente.organization, remetente.user, corpo)
    projeto = entrada["projeto"]
    return 200, {"projeto": {"id": projeto["id"], "nome": projeto["nome"]}, "resultado": resumo}
