"""Backups guardados → SAFs, linhas, plantios e histórico.

Refaz a organização inteira, do arquivo exportado mais antigo ao mais novo: assim um backup que chega fora de
ordem entra no lugar certo do histórico sem mudar o estado atual. Um backup só fala dos projetos que traz.
Plantios nunca são apagados (anotações de pessoas vão apontar para eles); os eventos de origem `backup` são
recalculados.
"""

import json
import math
from datetime import date, datetime, timezone

from django.db import transaction

import apps.extensoes.nucleo as nucleo
from apps.extensoes.nucleo import BUCKET_ENTRADA

from .models import EventoPlantio, Importacao, Linha, Plantio, Saf

#: O que, mudando entre dois backups, gera `alterado`.
CAMPOS = ("linha", "metro", "especie", "quantidade", "sementes", "observacao", "data_plantio")
_RAIO = 6371000


def meio_do_metro(geometria: list, metro: int) -> tuple[float, float] | None:
    """(lat, lon) do meio do metro `[metro, metro+1)` da linha. Mesma conta de `pt/js/geo/segmentador_linha.js`."""
    try:
        pontos = [(float(p["lat"]), float(p["lon"])) for p in geometria]
    except (KeyError, TypeError, ValueError):
        return None
    if len(pontos) < 2 or metro < 0:
        return None
    lat0, lon0 = (sum(c) / len(pontos) for c in zip(*pontos))
    por_lat = math.radians(1) * _RAIO
    por_lon = por_lat * math.cos(math.radians(lat0))
    xy = [((lon - lon0) * por_lon, (lat - lat0) * por_lat) for lat, lon in pontos]
    trechos = [math.dist(a, b) for a, b in zip(xy, xy[1:])]
    total = sum(trechos)
    if metro >= total:
        return None
    alvo = (metro + min(metro + 1, total)) / 2
    for (a, b), comprimento in zip(zip(xy, xy[1:]), trechos):
        if alvo <= comprimento:
            break
        alvo -= comprimento
    t = alvo / (comprimento or 1)
    x, y = a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])
    return lat0 + y / por_lat, lon0 + x / por_lon


def _numero(valor):
    return valor if isinstance(valor, (int, float)) and math.isfinite(valor) else None


def _data(valor) -> str | None:
    try:
        return datetime.fromtimestamp(valor / 1000, tz=timezone.utc).date().isoformat()
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _dicts(valor) -> list[dict]:
    return [v for v in valor if isinstance(v, dict)] if isinstance(valor, list) else []


def _com_id(registro) -> bool:
    return isinstance(registro, dict) and isinstance(registro.get("id"), str)


def _ler_plantios(entrada: dict):
    """(saf, linha, planta) do que estiver bem formado num projeto do backup."""
    for grupo in _dicts(entrada.get("safs")):
        if not _com_id(grupo.get("saf")):
            continue
        for item in _dicts(grupo.get("linhas")):
            if not _com_id(item.get("linha")):
                continue
            for planta in _dicts(item.get("plantas")):
                if _com_id(planta) and isinstance(planta.get("indice_metro"), int):
                    yield grupo["saf"], item["linha"], planta


def _estado(linha: dict, planta: dict) -> dict:
    return {"linha": linha["id"][:80], "metro": planta["indice_metro"],
            "especie": str(planta.get("especie") or "")[:200],
            "quantidade": _numero(planta.get("quantidade")), "sementes": _numero(planta.get("sementes")),
            "observacao": str(planta.get("observacao") or ""), "data_plantio": _data(planta.get("data_plantio"))}


@transaction.atomic
def reconstruir(organizacao) -> int:
    """Refaz a projeção da organização e devolve quantos plantios ela tem."""
    # ponytail: relê todos os arquivos a cada importação; se pesar, guardar o instantâneo por Importacao.
    backups = Importacao.objects.select_for_update().filter(tenant=organizacao).order_by("exportado_em", "recebido_em")
    safs, linhas, plantios, estados, presentes, eventos = {}, {}, {}, {}, {}, []
    for backup in backups:
        pacote = json.loads(nucleo.ler_blob(BUCKET_ENTRADA, backup.caminho).decode("utf-8-sig"))
        quando = datetime.fromtimestamp(backup.exportado_em / 1000, tz=timezone.utc)
        for entrada in pacote["projetos"]:
            projeto = entrada["projeto"]
            agora = {}
            for saf, linha, planta in _ler_plantios(entrada):
                safs[saf["id"][:80]] = {"projeto_origem": projeto["id"][:80], "projeto_nome": projeto["nome"][:200],
                                        "nome": str(saf.get("nome") or "SAF")[:200]}
                numero = linha.get("numero_linha")
                linhas[linha["id"][:80]] = {
                    "saf": saf["id"][:80], "numero": numero if isinstance(numero, int) else None,
                    "nome": str(linha.get("nome_original") or "")[:200],
                    "geometria": _dicts(linha.get("geometria"))}
                pid = planta["id"][:80]
                agora[pid] = _estado(linha, planta)
                plantios[pid] = str(planta.get("especie_id") or "")[:80]
            antes = presentes.get(projeto["id"], set())
            for pid, novo in agora.items():
                if pid not in antes:
                    eventos.append((pid, EventoPlantio.Tipo.APARECEU, quando, {}, novo))
                else:
                    mudou = [c for c in CAMPOS if estados[pid][c] != novo[c]]
                    if mudou:
                        eventos.append((pid, EventoPlantio.Tipo.ALTERADO, quando,
                                        {c: estados[pid][c] for c in mudou}, {c: novo[c] for c in mudou}))
                estados[pid] = novo
            eventos += [(pid, EventoPlantio.Tipo.SUMIU, quando, estados[pid], {}) for pid in antes - agora.keys()]
            presentes[projeto["id"]] = set(agora)

    def gravar(modelo, id_origem, campos):
        return modelo.objects.update_or_create(tenant=organizacao, id_origem=id_origem, defaults=campos)[0]

    obj_safs = {i: gravar(Saf, i, c) for i, c in safs.items()}
    obj_linhas = {i: gravar(Linha, i, {**c, "saf": obj_safs[c["saf"]]}) for i, c in linhas.items()}
    ativos = set().union(*presentes.values()) if presentes else set()
    obj_plantios = {}
    for pid, especie_origem in plantios.items():
        estado = estados[pid]
        linha = obj_linhas[estado["linha"]]
        lat, lon = meio_do_metro(linha.geometria, estado["metro"]) or (None, None)
        obj_plantios[pid] = gravar(Plantio, pid, {
            **estado, "linha": linha, "especie_origem": especie_origem, "lat": lat, "lon": lon,
            "data_plantio": date.fromisoformat(estado["data_plantio"]) if estado["data_plantio"] else None,
            "situacao": Plantio.Situacao.PRESENTE if pid in ativos else Plantio.Situacao.AUSENTE})
    EventoPlantio.objects.filter(plantio__tenant=organizacao, origem=EventoPlantio.Origem.BACKUP).delete()
    EventoPlantio.objects.bulk_create([
        EventoPlantio(plantio=obj_plantios[pid], tipo=tipo, quando=quando, antes=antes, depois=depois,
                      origem=EventoPlantio.Origem.BACKUP)
        for pid, tipo, quando, antes, depois in eventos])
    return len(obj_plantios)
