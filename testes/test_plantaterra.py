"""PlantaTerra: backup → artefatos, isolamento por organização e componentes."""
import json
import re
from pathlib import Path

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.accounts.models import Membership, Organization, User
from apps.artifacts.models import Artifact, AuditLog
from apps.federacao import blobs
from ia_plantaterra import importacao
from ia_plantaterra.models import EventoPlantio, Importacao, Plantio
from ia_plantaterra.projecao import meio_do_metro, reconstruir

pytestmark = pytest.mark.django_db
PACK = Path(importacao.__file__).parent / "static" / "ia_plantaterra" / "pack"


@pytest.fixture(autouse=True)
def garage(monkeypatch):
    guardado = {}
    monkeypatch.setattr(blobs, "gravar_blob", lambda b, c, dados, tipo="": guardado.__setitem__(c, dados))
    monkeypatch.setattr(blobs, "ler_blob", lambda b, c: guardado[c])
    return guardado


def _pessoa(nome, org=None, papel=Membership.Role.OWNER):
    user = User.objects.create_user(username=nome, password="x")
    org = org or Organization.objects.create(name=nome, slug=nome, org_type="individual", owner=user)
    Membership.objects.create(user=user, organization=org, role=papel)
    return user, org


def _backup(nome="Sítio", exportado_em=1000) -> bytes:
    return json.dumps({
        "formato": "plantaterra-backup", "formato_versao": 1, "exportado_em": exportado_em,
        "projetos": [{"projeto": {"id": "p1", "nome": nome}, "trilhas": [], "estacoes": [], "safs": [],
                      "elementos_contexto": []}],
        "especies": [{"id": "e1", "c": "Coffea arabica", "p": ["café"]}],
    }).encode()


def test_importa_projeto_e_especie_e_guarda_o_arquivo(garage):
    ana, org = _pessoa("ana")
    resumo = importacao.importar(org, ana, _backup())
    assert resumo == {"projetos": {"novos": 1}, "especies": {"novos": 1}}
    projeto = Artifact.objects.get(content__categoria=importacao.PROJETO)
    especie = Artifact.objects.get(content__categoria=importacao.ESPECIE)
    assert (projeto.classification_level, especie.classification_level) == ("restrito", "interno")
    assert especie.content["nome"] == "café"
    assert garage[projeto.content["arquivo"]] == _backup()
    assert AuditLog.objects.filter(operation="plantaterra.importar").count() == 2


def test_reimportar_atualiza_o_mesmo_e_nao_volta_atras():
    ana, org = _pessoa("ana")
    importacao.importar(org, ana, _backup())
    assert importacao.importar(org, ana, _backup())["projetos"] == {"iguais": 1}
    Artifact.objects.filter(content__categoria=importacao.PROJETO).update(classification_level="confidencial")
    assert importacao.importar(org, ana, _backup("Sítio novo", 2000))["projetos"] == {"atualizados": 1}
    assert importacao.importar(org, ana, _backup("Antigo", 500))["projetos"] == {"mais_antigos": 1}
    projeto = Artifact.objects.get(content__categoria=importacao.PROJETO)
    assert (projeto.content["nome"], projeto.classification_level) == ("Sítio novo", "confidencial")


@pytest.mark.parametrize("dados", [
    b"nao e json", b"[]", b'{"formato": "outro"}',
    b'{"formato": "plantaterra-backup", "formato_versao": 2}',
    b'{"formato": "plantaterra-backup", "formato_versao": 1, "exportado_em": 1, "projetos": [{}]}',
])
def test_arquivo_invalido_nao_grava_nada(dados, garage):
    ana, org = _pessoa("ana")
    with pytest.raises(importacao.ArquivoInvalido):
        importacao.importar(org, ana, dados)
    assert not Artifact.objects.exists() and not garage


def test_tela_exige_dono_ou_administrador(client):
    _, org = _pessoa("ana")
    beto, _ = _pessoa("beto", org, Membership.Role.MEMBER)
    client.force_login(beto)
    resposta = client.post("/plantaterra/", {"arquivo": SimpleUploadedFile("b.json", _backup())})
    assert resposta.status_code == 403 and not Artifact.objects.exists()


def test_tela_importa_e_lista(client):
    ana, _ = _pessoa("ana")
    client.force_login(ana)
    assert client.post("/plantaterra/", {"arquivo": SimpleUploadedFile("b.json", _backup())}).status_code == 302
    assert "Sítio" in client.get("/plantaterra/").content.decode()


def test_cada_arquivo_fica_listado_e_baixa_como_chegou(client):
    ana, org = _pessoa("ana")
    for dados in (_backup(), _backup(), _backup("Sítio novo", 2000), _backup("Antigo", 500)):
        importacao.importar(org, ana, dados)
    assert [i.exportado_em for i in Importacao.objects.all()] == [2000, 1000, 500]
    item = Importacao.objects.get(exportado_em=500)
    client.force_login(ana)
    assert f"/plantaterra/backups/{item.pk}/" in client.get("/plantaterra/").content.decode()
    resposta = client.get(f"/plantaterra/backups/{item.pk}/")
    assert resposta.content == _backup("Antigo", 500) and "attachment" in resposta["Content-Disposition"]
    assert AuditLog.objects.filter(operation="plantaterra.baixar_backup").count() == 1


def test_backup_so_para_dono_ou_administrador_da_organizacao(client):
    ana, org = _pessoa("ana")
    importacao.importar(org, ana, _backup())
    url = f"/plantaterra/backups/{Importacao.objects.get().pk}/"
    membro, _ = _pessoa("beto", org, Membership.Role.MEMBER)
    fora, _ = _pessoa("caio")
    for pessoa, esperado in ((membro, 403), (fora, 404)):
        client.force_login(pessoa)
        assert client.get(url).status_code == esperado


def _com_plantas(exportado_em, *plantas) -> bytes:
    pacote = json.loads(_backup(exportado_em=exportado_em))
    linha = {"id": "l1", "numero_linha": 1, "nome_original": "Linha 1",
             "geometria": [{"lat": -15.0, "lon": -47.0}, {"lat": -15.0, "lon": -46.9999}]}
    pacote["projetos"][0]["safs"] = [{"saf": {"id": "s1", "nome": "SAF 1"}, "linhas": [{"linha": linha, "plantas": [
        {"id": i, "indice_metro": metro, "especie": especie} for i, metro, especie in plantas]}]}]
    return json.dumps(pacote).encode()


def _linha_do_tempo(id_origem):
    return [(e.tipo, e.quando.timestamp() * 1000) for e in Plantio.objects.get(id_origem=id_origem).eventos.all()]


def test_historico_entre_backups_e_arquivo_antigo_nao_regride():
    ana, org = _pessoa("ana")
    importacao.importar(org, ana, _com_plantas(2000, ("a", 0, "café"), ("b", 1, "banana")))
    importacao.importar(org, ana, _com_plantas(3000, ("a", 2, "café")))
    importacao.importar(org, ana, _com_plantas(1000, ("a", 0, "café")))       # chega depois, é mais antigo
    importacao.importar(org, ana, _com_plantas(3000, ("a", 2, "café")))       # repetido
    assert _linha_do_tempo("a") == [("apareceu", 1000), ("alterado", 3000)]
    assert _linha_do_tempo("b") == [("apareceu", 2000), ("sumiu", 3000)]
    a, b = Plantio.objects.get(id_origem="a"), Plantio.objects.get(id_origem="b")
    assert (a.metro, a.situacao, b.situacao) == (2, "presente", "ausente")
    assert a.lon is not None and -47.0 < a.lon < -46.9999
    antes = Plantio.objects.count(), EventoPlantio.objects.count()
    assert reconstruir(org) == 2 and (Plantio.objects.count(), EventoPlantio.objects.count()) == antes
    assert Plantio.objects.get(id_origem="a").pk == a.pk


def test_plantios_isolados_por_organizacao(client):
    ana, org = _pessoa("ana")
    outro, _ = _pessoa("beto")
    importacao.importar(org, ana, _com_plantas(1000, ("a", 0, "café")))
    url = f"/plantaterra/plantios/{Plantio.objects.get().pk}/"
    client.force_login(ana)
    assert "café" in client.get("/plantaterra/plantios/?especie=caf&linha=1&saf=s1").content.decode()
    assert "Apareceu" in client.get(url).content.decode()
    client.force_login(outro)
    assert client.get(url).status_code == 404
    assert "café" not in client.get("/plantaterra/plantios/").content.decode()


def test_metro_fora_da_linha_nao_tem_posicao():
    assert meio_do_metro([{"lat": 0, "lon": 0}, {"lat": 0, "lon": 0.0001}], 99) is None


def test_leitura_dos_componentes_isola_por_organizacao(client):
    ana, org = _pessoa("ana")
    outro, _ = _pessoa("beto")
    importacao.importar(org, ana, _backup())
    base = "/agora/api/v1/dominio/plantaterra/projetos/"
    client.force_login(ana)
    (projeto,) = client.get(base).json()["results"]
    assert client.get(f"{base}{projeto['id']}/").json()["dados"]["projeto"]["nome"] == "Sítio"
    client.force_login(outro)
    assert client.get(base).json()["results"] == []
    assert client.get(f"{base}{projeto['id']}/").status_code == 404


def test_imports_e_estilos_dos_componentes_existem():
    """Toda referência relativa do pack aponta para um arquivo: a cópia não pode estar incompleta."""
    faltam = []
    for arquivo in [*PACK.rglob("*.js"), *PACK.rglob("*.html")]:
        if arquivo.name == "ol.js":
            continue
        for alvo in re.findall(r"""(?:from\s+|import\s+|href=|new URL\()['"](\.{1,2}/[^'"]+)['"]""", arquivo.read_text()):
            if not (arquivo.parent / alvo).is_file():
                faltam.append(f"{arquivo.relative_to(PACK)} → {alvo}")
    assert faltam == []


# ── envio de um projeto por vez (ADR 030) ───────────────────────────────────

def _projeto(pid="p1", nome="Sítio", especie="e1", exportado_em=1000, plantas=None, especies=None) -> bytes:
    plantas = [{"id": f"{pid}-pl", "indice_metro": 1, "especie_id": especie}] if plantas is None else plantas
    return json.dumps({
        "formato": "plantaterra-backup", "formato_versao": 1, "exportado_em": exportado_em,
        "projetos": [{"projeto": {"id": pid, "nome": nome}, "trilhas": [], "estacoes": [], "elementos_contexto": [],
                      "safs": [{"saf": {"id": f"{pid}-s"}, "linhas": [{"linha": {"id": f"{pid}-l"}, "plantas": plantas}]}]}],
        "especies": [{"id": "e1", "c": "Coffea arabica", "p": ["café"]}] if especies is None else especies,
    }).encode()


def test_envio_de_um_projeto_grava_e_diz_o_resultado(garage):
    from ia_plantaterra import recebimento
    ana, org = _pessoa("ana")
    remetente = type("R", (), {"organization": org, "user": ana})()
    status, corpo = recebimento.receber(remetente, _projeto())
    assert status == 200 and corpo["projeto"] == {"id": "p1", "nome": "Sítio"}
    assert corpo["resultado"]["projetos"] == {"novos": 1}
    assert recebimento.receber(remetente, _projeto())[1]["resultado"]["projetos"] == {"iguais": 1}   # idempotente
    assert recebimento.receber(remetente, _projeto(exportado_em=500, nome="Antigo"))[1]["resultado"]["projetos"] == {"mais_antigos": 1}
    assert Artifact.objects.get(content__categoria=importacao.PROJETO).content["nome"] == "Sítio"


def test_envio_recusa_mais_de_um_projeto_e_especie_sem_uso(garage):
    from ia_plantaterra import recebimento
    ana, org = _pessoa("ana")
    remetente = type("R", (), {"organization": org, "user": ana})()
    dois = json.loads(_backup())
    dois["projetos"].append({"projeto": {"id": "p2", "nome": "Outro"}})
    assert recebimento.receber(remetente, json.dumps(dois).encode()) == (422, {"error": "envie um projeto por vez."})
    solta = _projeto(especies=[{"id": "e1", "c": "x"}, {"id": "e9", "c": "y"}])
    assert recebimento.receber(remetente, solta)[0] == 422
    assert recebimento.receber(remetente, b"nao e json")[0] == 422
    assert not Artifact.objects.exists()   # nada é gravado quando o envio é recusado


def test_enviar_outro_projeto_nao_apaga_os_plantios_do_primeiro(garage):
    from ia_plantaterra import recebimento
    ana, org = _pessoa("ana")
    remetente = type("R", (), {"organization": org, "user": ana})()
    recebimento.receber(remetente, _projeto("p1"))
    recebimento.receber(remetente, _projeto("p2", nome="Outra", exportado_em=2000))
    assert Plantio.objects.filter(tenant=org).count() == 2
    assert not EventoPlantio.objects.filter(plantio__tenant=org, tipo=EventoPlantio.Tipo.SUMIU).exists()


def test_pela_porta_de_entrada_do_nucleo_com_token_de_dispositivo(garage):
    from django.test import Client
    from apps.accounts import dispositivos
    ana, org = _pessoa("ana")
    _, segredo = dispositivos.criar(ana, org, "celular", "plantaterra.projeto")
    resp = Client().post("/entrada/plantaterra.projeto/", data=_projeto(), content_type="application/json",
                         HTTP_AUTHORIZATION=f"Bearer {segredo}")
    assert resp.status_code == 200 and resp.json()["projeto"]["id"] == "p1"
    assert Artifact.objects.filter(tenant=org, content__categoria=importacao.PROJETO).count() == 1
