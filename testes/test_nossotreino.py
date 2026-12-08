"""NossoTreino: envio idempotente, leitura isolada e o vínculo entre quem acompanha e o aluno."""
import base64
import json
import uuid

import pytest
from django.test import Client as Navegador

from apps.accounts.models import Membership, Organization, User
from apps.accounts.services import finalizar_cadastro
from apps.artifacts.models import AuditLog
from apps.extensoes.entrada_oidc import Remetente
from apps.federacao import blobs
from ia_nossotreino.entrega import entregar
from ia_nossotreino.models import Registro, Vinculo
from ia_nossotreino.recebimento import receber

pytestmark = pytest.mark.django_db
ALUNO, OUTRO = str(uuid.uuid4()), str(uuid.uuid4())
JPEG = b"\xff\xd8\xff\xe0" + b"0" * 32


@pytest.fixture(autouse=True)
def garage(monkeypatch):
    guardado = {}
    monkeypatch.setattr(blobs, "gravar_blob", lambda b, c, dados, tipo="": guardado.__setitem__(c, dados))
    monkeypatch.setattr(blobs, "ler_blob", lambda b, c: guardado[c])
    return guardado


def _quem(nome):
    user = User.objects.create_user(username=nome, password="senha-forte-123")
    finalizar_cadastro(user)
    org = Membership.objects.get(user=user).organization
    return Remetente(user=user, organization=org, nome="NossoTreino", escopo="nossotreino.registros")


def _registro(tipo="historico", rid="r1", quando=10, aluno=ALUNO, dados=None):
    return {"aluno": {"id": aluno, "nome": "Meu perfil"}, "tipo": tipo, "id": rid, "atualizado_em": quando,
            "dados": dados if dados is not None else {"cargaKg": 20}}


def _enviar(quem, *registros):
    corpo = json.dumps({"formato": "nossotreino-registros", "formato_versao": 1, "registros": list(registros)}).encode()
    return receber(quem, corpo)


def _foto(rid="f1", aluno=ALUNO):
    return _registro("foto", rid, aluno=aluno, dados={"avaliacaoId": "a1", "tipoMime": "image/jpeg",
                                                      "dadosBase64": base64.b64encode(JPEG).decode()})


def _ids(quem, **p):
    return sorted(r["id"] for r in entregar(quem, p)[1]["registros"])


def test_envio_idempotente_e_nunca_troca_o_novo_pelo_antigo():
    ana = _quem("ana")
    assert _enviar(ana, _registro())[1]["resultado"]["novos"] == 1
    assert _enviar(ana, _registro())[1]["resultado"]["iguais"] == 1
    assert _enviar(ana, _registro(quando=5, dados={"cargaKg": 1}))[1]["resultado"]["mais_antigos"] == 1
    assert _enviar(ana, _registro(quando=20, dados={"cargaKg": 30}))[1]["resultado"]["atualizados"] == 1
    assert Registro.objects.get().dados == {"cargaKg": 30}


def test_classificacao_foto_no_armazenamento_e_volta_inteira(garage):
    ana = _quem("ana")
    _enviar(ana, _registro(), _foto())
    foto = Registro.objects.get(tipo="foto")
    assert foto.classificacao == "confidencial" and "dadosBase64" not in foto.dados and garage[foto.arquivo] == JPEG
    assert Registro.objects.get(tipo="historico").classificacao == "restrito"
    volta = next(r for r in entregar(ana, {})[1]["registros"] if r["tipo"] == "foto")
    assert base64.b64decode(volta["dados"]["dadosBase64"]) == JPEG


def test_lote_invalido_nao_grava_nada():
    ana = _quem("ana")
    assert _enviar(ana, _registro(), _registro(tipo="senha", rid="r2"))[0] == 422
    assert receber(ana, b"nao e json")[0] == 422
    assert _enviar(ana, _registro("foto", dados={"dadosBase64": base64.b64encode(b"<html>").decode()}))[0] == 422
    assert not Registro.objects.exists()


def test_cada_um_le_so_o_seu_e_o_cursor_pagina():
    ana, bia = _quem("ana"), _quem("bia")
    _enviar(ana, _registro(rid="a1"), _registro(rid="a2"))
    _enviar(bia, _registro(rid="b1"))
    assert _ids(ana) == ["a1", "a2"] and _ids(bia) == ["b1"]
    cursor = entregar(ana, {})[1]["cursor"]
    assert _ids(ana, depois=cursor) == []
    _enviar(ana, _registro(rid="a3"))
    assert _ids(ana, depois=cursor) == ["a3"]
    assert entregar(ana, {"depois": "lixo"})[0] == 422
    assert AuditLog.objects.filter(operation="nossotreino.ler").exists()


def test_vinculo_so_vale_depois_de_aceito_so_para_o_aluno_e_se_encerra():
    prof, aluna = _quem("prof"), _quem("aluna")
    _enviar(prof, _registro("plano", "plano-1"), _registro("plano", "plano-x", aluno=OUTRO))
    web_prof, web_aluna = Navegador(), Navegador()
    web_prof.force_login(prof.user)
    web_aluna.force_login(aluna.user)
    web_prof.post("/nossotreino/", {"acao": "convidar", "aluno": ALUNO, "usuario": "aluna"})
    assert _ids(aluna) == []                                  # convidada, ainda não aceitou
    antes = entregar(aluna, {})[1]["vinculos"]
    vinculo = Vinculo.objects.get()
    assert web_prof.post("/nossotreino/", {"acao": "aceitar", "vinculo": vinculo.pk}).status_code == 404
    assert "quer acompanhar" in web_aluna.get("/nossotreino/").content.decode()
    web_aluna.post("/nossotreino/", {"acao": "aceitar", "vinculo": vinculo.pk})
    assert _ids(aluna) == ["plano-1"]                         # nunca o outro aluno do professor
    assert entregar(aluna, {})[1]["vinculos"] != antes
    _enviar(aluna, _registro(rid="serie-da-aluna"), _registro(rid="outro-dela", aluno=str(uuid.uuid4())))
    assert _ids(prof) == ["plano-1", "plano-x", "serie-da-aluna"]
    web_aluna.post("/nossotreino/", {"acao": "encerrar", "vinculo": vinculo.pk})
    assert _ids(prof) == ["plano-1", "plano-x"]
    assert _ids(aluna) == ["outro-dela", "serie-da-aluna"]


def test_so_convida_sobre_aluno_que_a_propria_pessoa_enviou_e_nao_revela_usuarios():
    prof, intruso = _quem("prof"), _quem("intruso")
    _enviar(prof, _registro())
    web = Navegador()
    web.force_login(intruso.user)
    assert web.post("/nossotreino/", {"acao": "convidar", "aluno": ALUNO, "usuario": "prof"}).status_code == 404
    web.force_login(prof.user)
    resposta = web.post("/nossotreino/", {"acao": "convidar", "aluno": ALUNO, "usuario": "ninguem"}, follow=True)
    assert "Convite registrado" in resposta.content.decode() and not Vinculo.objects.exists()


def test_professor_que_sai_da_organizacao_perde_o_vinculo():
    prof, aluna = _quem("prof"), _quem("aluna")
    equipe = Organization.objects.create(name="Academia", slug="academia", org_type="team", owner=aluna.user)
    Membership.objects.create(user=prof.user, organization=equipe, role=Membership.Role.MEMBER)
    na_equipe = Remetente(user=prof.user, organization=equipe, nome="x", escopo="nossotreino.registros")
    _enviar(na_equipe, _registro("plano", "p"))
    Vinculo.objects.create(tenant=equipe, professor=prof.user, convidado=aluna.user, aluno=ALUNO,
                           aluno_nome="A", estado=Vinculo.ACEITO)
    assert _ids(aluna) == ["p"]
    Membership.objects.filter(user=prof.user, organization=equipe).delete()
    assert _ids(aluna) == []
