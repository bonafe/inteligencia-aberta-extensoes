#!/usr/bin/env bash
# Copia os componentes do PlantaTerra para a extensão (premissa: a cópia nunca se edita; corrija na origem).
#
#   scripts/sincronizar_plantaterra.sh [../plantaterra]            copia e registra a origem
#   scripts/sincronizar_plantaterra.sh --conferir [../plantaterra] falha se a cópia estiver diferente
set -euo pipefail
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
CONFERIR=0; if [ "${1:-}" = "--conferir" ]; then CONFERIR=1; shift; fi
ORIGEM="${1:-$RAIZ/../plantaterra}"
FONTE="$ORIGEM/src/html"
DESTINO="$RAIZ/ia_plantaterra/static/ia_plantaterra/pack/pt"
ARQUIVOS=(
  js/componentes/matriz_saf.js js/componentes/mapa_projeto.js js/componentes/util_dom.js
  js/dominio/nivelamento.js
  js/geo/geodesia.js js/geo/segmentador_linha.js js/geo/matriz_saf.js
  js/geo/curvas_de_nivel.js js/geo/idw.js js/geo/marching_squares.js
  css/componentes/matriz_saf.css css/componentes/mapa_projeto.css
  vendor/openlayers/ol.js vendor/openlayers/ol.css vendor/openlayers/LICENSE.md
)
if [ "$CONFERIR" = 1 ]; then
  for a in "${ARQUIVOS[@]}"; do cmp "$FONTE/$a" "$DESTINO/$a"; done
  echo "cópia em dia"; exit 0
fi
rm -rf "$DESTINO"
for a in "${ARQUIVOS[@]}"; do mkdir -p "$DESTINO/$(dirname "$a")"; cp "$FONTE/$a" "$DESTINO/$a"; done
SUJO=""; [ -z "$(git -C "$ORIGEM" status --porcelain -- src/html)" ] || SUJO=" (com mudanças ainda não commitadas)"
printf 'Cópia de plantaterra/src/html, commit %s%s.\nNão editar: scripts/sincronizar_plantaterra.sh\n' \
  "$(git -C "$ORIGEM" rev-parse --short HEAD)" "$SUJO" > "$DESTINO/ORIGEM.txt"
echo "copiados ${#ARQUIVOS[@]} arquivos"
