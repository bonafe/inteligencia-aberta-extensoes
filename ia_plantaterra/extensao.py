"""Manifesto do PlantaTerra: o back up do aplicativo vira artefatos e os componentes dele aparecem no Agora."""

from apps.extensoes.contrato import Entrada, Extensao, ItemMenu, PackUI, TipoDado, Vocabulario

EXTENSAO = Extensao(
    nome="plantaterra",
    rotulo="PlantaTerra",
    versao="1",
    requer_api=7,
    vocabulario=Vocabulario(prefixo="pt", uri="https://w3id.org/inteligencia-aberta/plantaterra/v1#"),
    urls="ia_plantaterra.urls",
    prefixo_url="plantaterra/",
    dominio_urls="ia_plantaterra.urls_dominio",
    tipos=(
        # Perímetro e pontos de leitura localizam a propriedade da pessoa.
        TipoDado("pt:Projeto", "Projeto (propriedade)", piso="restrito"),
        TipoDado("pt:Plantio", "Plantio", piso="restrito"),
        TipoDado("pt:Especie", "Ficha de espécie", piso="publico"),
    ),
    entradas=(Entrada("plantaterra.projeto", "PlantaTerra (um projeto por envio)", "ia_plantaterra.recebimento.receber"),),
    menu=(ItemMenu("PlantaTerra", "plantaterra:projetos"),),
    packs=(PackUI(base="ia_plantaterra/pack/", manifestos=(
        "ia-pt-projetos/ia-pt-projetos.manifest.json",
        "ia-pt-mapa/ia-pt-mapa.manifest.json",
        "ia-pt-saf/ia-pt-saf.manifest.json",
    )),),
)
