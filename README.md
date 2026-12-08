# Extensões do Inteligência Aberta

Domínios que rodam sobre o núcleo do Inteligência Aberta sem fazer parte dele
(ADR 024 do núcleo). Cada pacote é uma extensão de domínio (ADR 022/023): vocabulário próprio, tipos com piso
de classificação, telas e projeções, e fala com o núcleo **só** por `apps.extensoes.nucleo` e
`apps.extensoes.contrato`.

| Pacote | Entry point | Tela | O que faz | Docs |
|---|---|---|---|---|
| `ia_gastos` | `gastos` | `/gastos/` | Faturas e extratos viram movimentos de conta, categorias e estabelecimentos, sem LLM | [docs/gastos.md](docs/gastos.md) |
| `ia_localizacao` | `localizacao` | `/localizacao/` | Trilha do telefone (Overland) vira permanências e cruza com os Gastos; depende de `ia_gastos` | [docs/localizacao.md](docs/localizacao.md) |
| `ia_nossotreino` | `nossotreino` | `/nossotreino/` | Recebe treinos, medidas e fotos do NossoTreino, devolve ao aparelho e liga professor e aluno | [docs/nossotreino.md](docs/nossotreino.md) |
| `ia_plantaterra` | `plantaterra` | `/plantaterra/` | Backup do PlantaTerra vira artefatos; o mapa e a matriz do app aparecem no Agora | [docs/plantaterra.md](docs/plantaterra.md) |
| `ia_saude` | `saude` | `/saude/` | Laudos de exame viram histórico por analito; o laudo sobe a confidencial | [docs/saude.md](docs/saude.md) |

Os *labels* do Django são `financeiro` e `saude` (os mesmos de quando viviam no núcleo): tabelas e
migrations não mudaram.

## Ligar numa instância

No `.env` do núcleo:

```bash
EXTENSOES_DIR=../inteligencia-aberta-extensoes      # montada só leitura em /opt/ia-extensoes
EXTENSOES=ia_gastos.apps.GastosConfig,ia_saude.apps.SaudeConfig,ia_localizacao.apps.LocalizacaoConfig,ia_plantaterra.apps.PlantaTerraConfig,ia_nossotreino.apps.NossoTreinoConfig
```

e recrie portal, workers, beat (e, em produção, o `bootstrap`, que aplica as migrations). Detalhes em
`docs/deploy.md` do núcleo.

## Testes

Rodam dentro do container do portal do núcleo, que tem o Django, o banco e o próprio núcleo:

```bash
NUCLEO=../inteligencia-aberta scripts/testar.sh
```

Mudou um nome da porta `apps.extensoes.nucleo` no núcleo? Rode esta suíte também.
