"""Manifesto do NossoTreino: o aplicativo envia cada treino, medida e foto, e lê de volta o que é da pessoa."""

from apps.extensoes.contrato import Entrada, Extensao, ItemMenu, TipoDado, Vocabulario

EXTENSAO = Extensao(
    nome="nossotreino",
    rotulo="NossoTreino",
    versao="1",
    requer_api=8,
    vocabulario=Vocabulario(prefixo="nt", uri="https://w3id.org/inteligencia-aberta/nossotreino/v1#"),
    urls="ia_nossotreino.urls",
    prefixo_url="nossotreino/",
    tipos=(
        TipoDado("nt:Treino", "Plano e execução de treino", piso="restrito"),
        TipoDado("nt:Corpo", "Medidas e fotos corporais", piso="confidencial"),
    ),
    entradas=(Entrada("nossotreino.registros", "NossoTreino (treinos, medidas e fotos)",
                      "ia_nossotreino.recebimento.receber", entregar="ia_nossotreino.entrega.entregar"),),
    menu=(ItemMenu("NossoTreino", "nossotreino:painel"),),
)
