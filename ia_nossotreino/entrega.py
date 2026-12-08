"""`GET /entrada/nossotreino.registros/?depois=<cursor>`: os registros que a pessoa pode ver, em páginas.

O cursor é `<modificado_em ISO>|<id>`. `vinculos` é a assinatura dos vínculos aceitos: quando muda, o
aplicativo recomeça do zero, porque entram registros mais antigos que o cursor.
"""

import base64
import uuid

from django.db.models import Q
from django.utils.dateparse import parse_datetime

import apps.extensoes.nucleo as nucleo
from apps.extensoes.nucleo import BUCKET_ENTRADA, AuditLog, hash_ni

from .acesso import vinculos_vigentes, visiveis

PAGINA, BYTES_POR_PAGINA = 200, 4 * 1024 * 1024


def entregar(leitor, parametros: dict) -> tuple[int, dict]:
    consulta = visiveis(leitor.user, leitor.organization).order_by("modificado_em", "id")
    cursor = parametros.get("depois", "")
    if cursor:
        try:
            quando, _, ultimo = cursor.partition("|")
            quando, ultimo = parse_datetime(quando), uuid.UUID(ultimo)
            assert quando is not None
        except (ValueError, AssertionError):
            return 422, {"error": "cursor inválido."}
        consulta = consulta.filter(Q(modificado_em__gt=quando) | Q(modificado_em=quando, id__gt=ultimo))
    registros, bytes_, mais, alheios = [], 0, False, 0
    for r in consulta[: PAGINA + 1].iterator():
        dados = r.dados
        if r.arquivo:
            conteudo = base64.b64encode(nucleo.ler_blob(BUCKET_ENTRADA, r.arquivo)).decode()
            dados = {**dados, "dadosBase64": conteudo}
        tamanho = len(str(dados))
        if len(registros) == PAGINA or (registros and bytes_ + tamanho > BYTES_POR_PAGINA):
            mais = True
            break
        registros.append({"aluno": {"id": str(r.aluno), "nome": r.aluno_nome}, "tipo": r.tipo, "id": r.rid,
                          "atualizado_em": r.atualizado_em, "dados": dados})
        bytes_ += tamanho
        alheios += r.tenant_id != leitor.organization.pk
        cursor = f"{r.modificado_em.isoformat()}|{r.id}"
    assinatura = hash_ni("|".join(sorted(str(v.pk) for v in vinculos_vigentes(leitor.user))).encode())[-16:]
    if registros:
        AuditLog.objects.create(user=leitor.user, organization=leitor.organization, operation="nossotreino.ler",
                                outcome="permitido", metadata={"registros": len(registros),
                                                               "de_outra_organizacao": alheios, "app": leitor.nome})
    return 200, {"registros": registros, "cursor": cursor, "mais": mais, "vinculos": assinatura}
