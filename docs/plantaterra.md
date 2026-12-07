# PlantaTerra

O [PlantaTerra](https://github.com/bonafe/plantaterra) continua funcionando sozinho, sem servidor. Esta
extensão recebe o que ele exporta e mostra no Ultima Agora, com os componentes do próprio aplicativo.

## Usar

1. No aplicativo, "⭳ Backup" gera o `.json`.
2. Em `/plantaterra/`, dono ou administrador da organização importa o arquivo.
3. No Agora, adicione "Projetos do PlantaTerra" e ligue a saída ao "Mapa da propriedade" e à "Matriz do SAF".

## O que vira artefato

| Artefato (`arquivo`) | `content.categoria` | Nível |
|---|---|---|
| Um projeto inteiro (perímetros, estações e leituras, SAFs, linhas, plantas, contexto) | `plantaterra.projeto` | `restrito` |
| Cada ficha de espécie que o backup traz | `plantaterra.especie` | `interno` |

Linhas, metros e leituras ficam dentro do projeto, com os UUIDs do aplicativo. O arquivo recebido é
guardado como veio no bucket `inteligencia-aberta-entrada`. Reimportar atualiza pelo ID de origem; um
arquivo exportado antes do que já está não troca nada, e a classificação nunca desce.

## Envio de um projeto por vez

Além do arquivo, a instância recebe **um projeto por envio** pela porta de entrada `plantaterra.projeto`
(`POST /entrada/plantaterra.projeto/`, ADR 030 do núcleo), com o token de dispositivo ou o token OIDC do
aplicativo (escopo `entrada:plantaterra.projeto`). O corpo é o mesmo `plantaterra-backup` v1, mas:

- **exatamente um projeto** (a pessoa escolhe qual); dois ou mais são recusados com 422;
- **só as fichas de espécie que as plantas dele usam** (`especie_id`); ficha que sobra é recusada;
- nada é gravado se o envio for recusado; reenviar o mesmo projeto não muda nada (`iguais`), e um envio
  exportado antes do que já está não troca nada (`mais_antigos`).

Resposta: `{"projeto": {"id", "nome"}, "resultado": {...}}`. Enviar outro projeto **não apaga** os plantios
do primeiro (o "sumiu" é por projeto). O que vale para o tamanho é o limite da porta (5 MB por envio).
**Ainda não há** o lado do aplicativo: ele continua sem falar com a instância.

## Backups

Cada arquivo importado fica listado em `/plantaterra/` (dono ou administrador) e pode ser baixado como
chegou; o download é auditado. Arquivos importados antes dessa lista só entram nela se forem importados de
novo. O arquivo está na própria instância: guarde também uma cópia fora. Restaurar num aparelho que não tem o
projeto mantém os IDs (aplicativo versão 92 em diante).

Depois de atualizar a extensão: `docker compose exec portal python manage.py migrate`.

## Plantios e histórico

`/plantaterra/plantios/` lista os registros de plantio (filtro por espécie, SAF e linha) e a linha do tempo de
cada um: `apareceu`, `alterado`, `sumiu`. É uma projeção dos backups guardados
(`manage.py reconstruir_plantaterra` a refaz). A data é a da exportação, não a do campo; `sumiu` não quer
dizer que a planta morreu; e um registro pode ser várias mudas, não um indivíduo. Reimporte o backup depois
de atualizar para preencher as tabelas.

## Componentes

`static/ia_plantaterra/pack/pt/` é **cópia** do PlantaTerra (não editar):
`scripts/sincronizar_plantaterra.sh`, e `--conferir` para saber se está em dia. Os adaptadores
`ia-pt-*` são o único código que conhece o Agora.

O mapa de fundo começa **desligado**: pedir os blocos ao OpenStreetMap revela a região olhada.

## Limites desta versão

- Só leitura no Inteligência Aberta; editar é no aplicativo.
- O envio direto do aplicativo e a sincronização não existem: a integração é por arquivo.
- O KMZ original não é guardado; chega o que o aplicativo extraiu dele.
- Importar no aplicativo um projeto que já está no aparelho (ou usar uma versão anterior à 92) cria IDs novos:
  exportar essa cópia gera outro projeto aqui.
- Excluir um projeto no aplicativo não o exclui aqui.
