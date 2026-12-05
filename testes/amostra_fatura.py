"""Fatura sintética para os testes (cópia da amostra de `tests/test_parser_pagina.py` do núcleo)."""

TITULO = '<tr><td></td><td class="tituloLancamento">{}</td><td class="tituloLancamento"></td><td class="tituloLancamento"></td></tr>'
LINHA = "<tr><td>{}</td><td>{}</td><td>R$</td><td>{}</td></tr>"


def fatura(itens_a, itens_b, saldo="100,00", total=None, vencimento="28/10/2026"):
    """Fatura sintética: duas seções, uma linha de cotação (informativa) e o saldo anterior (especial)."""
    def valor(v):
        return float(v.replace(".", "").replace(",", "."))
    soma = valor(saldo) + sum(valor(v) for _, _, v in itens_a + itens_b)
    total = total or f"{soma:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    linhas = (
        [LINHA.format("", "SALDO FATURA ANTERIOR", saldo), TITULO.format("Restaurantes")]
        + [LINHA.format(*i) for i in itens_a]
        + ["<tr><td></td><td>Cotação do Dólar de 22/09: R$ 5,31</td><td></td><td></td></tr>",
           TITULO.format("Supermercados")]
        + [LINHA.format(*i) for i in itens_b]
    )
    return f"""<html><body>
<div class="vencimentoFatura"><span class="tituloVencimento">Vencimento</span><br>{vencimento}</div>
<table class="resumo"><tr><td>Saldo anterior</td><td>{saldo}</td></tr>
<tr><td>Total da fatura - R$</td><td>{total}</td></tr></table>
<div class="lancamentos"><table>
<tr><td>Data</td><td>Transações</td><td>Moeda</td><td>Valor</td></tr>
{''.join(linhas)}
</table></div></body></html>"""


A = [("01/09", "BAR UM", "10,00"), ("02/09", "BAR DOIS", "20,50"), ("03/09", "BAR TRES", "5,00"),
     ("04/09", "BAR QUATRO", "1,25")]
B = [("05/09", "MERCADO UM", "100,00"), ("06/09", "MERCADO DOIS", "7,10"), ("07/09", "MERCADO TRES", "3,00"),
     ("08/09", "MERCADO QUATRO", "2,40")]
AMOSTRA = fatura(A, B)
OUTRO_MES = fatura([("01/10", "BAR CINCO", "50,00"), ("02/10", "BAR SEIS", "1,00"), ("03/10", "BAR SETE", "2,00")],
                   [("05/10", "MERCADO OITO", "9,99"), ("06/10", "MERCADO NOVE", "0,01")],
                   saldo="200,00", vencimento="28/11/2026")


def campo(nome, tipo, exemplo, obrigatorio=True):
    return {"nome": nome, "tipo": tipo, "descricao": "", "obrigatorio": obrigatorio, "exemplo": exemplo}


SCHEMA = {
    "descricao": "Fatura de cartão",
    "campos": [campo("vencimento", "data", "28/10/2026"), campo("total_fatura", "valor", "249,25"),
               campo("saldo_anterior", "valor", "100,00"), campo("pagamento_minimo", "valor", "", False)],
    "listas": [{"nome": "lancamentos", "descricao": "", "secoes": True, "estrutura": "lancamentos", "campos": [
        campo("data", "data", "01/09"), campo("transacoes", "texto", "BAR UM"),
        campo("moeda", "texto", "R$"), campo("valor", "valor", "10,00")]}],
    "invariantes": [{"tipo": "soma", "lista": "lancamentos", "campo": "valor", "mais": ["saldo_anterior"],
                     "igual_a": "total_fatura", "descricao": "saldo + lançamentos = total"}],
}
