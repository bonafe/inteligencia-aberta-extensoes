#!/usr/bin/env bash
# Roda os testes das extensões dentro do container do portal do núcleo, com esta pasta montada em
# /opt/ia-extensoes (EXTENSOES_DIR no .env do núcleo) e as extensões ligadas só para esta execução.
#
#   NUCLEO=../inteligencia-aberta scripts/testar.sh [argumentos do pytest]
set -euo pipefail
NUCLEO="${NUCLEO:-$(cd "$(dirname "$0")/../../inteligencia-aberta" && pwd)}"
cd "$NUCLEO"
exec docker compose exec -T -w /opt/ia-extensoes \
  -e EXTENSOES="ia_gastos.apps.GastosConfig,ia_saude.apps.SaudeConfig,ia_localizacao.apps.LocalizacaoConfig,ia_plantaterra.apps.PlantaTerraConfig,ia_nossotreino.apps.NossoTreinoConfig" \
  portal python -m pytest -q -p no:cacheprovider "$@"
