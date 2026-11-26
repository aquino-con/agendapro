# -*- coding: utf-8 -*-
"""Testes do fechamento unificado (serviço + produtos, pagamento dividido e troco)."""
from datetime import date, datetime, time, timedelta

import pytest

from app.db.repositories import (
    AgendamentoRepo, ConfigRepo, EstoqueRepo, FinanceiroRepo, Pagamento, ProdutoRepo, VendaRepo,
)
from app.domain import agenda
from app.domain.models import Produto, Venda, VendaItem
from app.services import fechamento, pdv as regras_pdv

HOJE = date.today()
SEGUNDA = HOJE + timedelta(days=(7 - HOJE.weekday()) % 7 or 7)


def _preparar(bd, dados, valor_servico=100.0, estoque=5, preco_produto=50.0, quantidade=2):
    """Atendimento do dia + produto com estoque, prontos para o fechamento."""
    inicio = datetime.combine(HOJE if HOJE.weekday() < 6 else SEGUNDA, time(10, 0))
    _, _, ag_id = agenda.agendar(
        dados["cliente1"], dados["profissional_id"], dados["servico_id"],
        inicio, 30, valor_servico, bd=bd)
    produto_id = ProdutoRepo(bd).salvar(
        Produto(nome="Pomada", preco_custo=10.0, preco_venda=preco_produto))
    EstoqueRepo(bd).movimentar(produto_id, "entrada", estoque)
    itens = [VendaItem(produto_id=produto_id, descricao="Pomada",
                       quantidade=quantidade, preco_unitario=preco_produto)]
    return ag_id, produto_id, itens


# ------------------------------------------------------------------ resumo
def test_resumo_soma_servico_e_produtos(bd, dados):
    ag_id, _, itens = _preparar(bd, dados, valor_servico=100.0, preco_produto=50.0, quantidade=2)
    agendamento = AgendamentoRepo(bd).obter(ag_id)
    resultado = fechamento.resumo(agendamento, itens, desconto_produtos=10.0)
    assert resultado.servicos == 100.0
    assert resultado.produtos == 90.0          # 100 - 10 de desconto
    assert resultado.desconto == 10.0
    assert resultado.total == 190.0
    assert resultado.tem_produtos is True


def test_resumo_sem_produtos(bd, dados):
    ag_id, _, _ = _preparar(bd, dados, valor_servico=80.0)
    agendamento = AgendamentoRepo(bd).obter(ag_id)
    resultado = fechamento.resumo(agendamento, [], 0.0)
    assert resultado.produtos == 0.0
    assert resultado.total == 80.0
    assert resultado.tem_produtos is False


# ------------------------------------------------------------------ pagamentos
def test_pagamento_unico_e_troco(bd):
    exato = fechamento.validar_pagamentos([("Pix", 100.0)], 100.0)
    assert exato.ok and exato.troco == 0.0 and exato.falta == 0.0

    com_troco = fechamento.validar_pagamentos([("Dinheiro", 150.0)], 100.0)
    assert com_troco.ok and com_troco.troco == 50.0

    faltando = fechamento.validar_pagamentos([("Pix", 70.0)], 100.0)
    assert not faltando.ok and faltando.falta == 30.0
    assert "Faltam" in faltando.mensagem


def test_pagamento_dividido(bd):
    dividido = fechamento.validar_pagamentos([("Pix", 60.0), ("Dinheiro", 40.0)], 100.0)
    assert dividido.ok and dividido.pago == 100.0 and dividido.troco == 0.0

    dividido_com_troco = fechamento.validar_pagamentos(
        [("Pix", 60.0), ("Dinheiro", 60.0)], 100.0)
    assert dividido_com_troco.ok and dividido_com_troco.troco == 20.0


def test_troco_exige_dinheiro(bd):
    """Excesso pago só vira troco se houver dinheiro envolvido."""
    cartao = fechamento.validar_pagamentos([("Cartão de crédito", 120.0)], 100.0)
    assert not cartao.ok
    assert "troco" in cartao.mensagem.lower()
    assert cartao.detalhes

    misto = fechamento.validar_pagamentos(
        [("Cartão de crédito", 80.0), ("Dinheiro", 40.0)], 100.0)
    assert misto.ok and misto.troco == 20.0


def test_pagamento_invalido(bd):
    assert not fechamento.validar_pagamentos([], 100.0).ok
    assert not fechamento.validar_pagamentos([("Pix", 0.0)], 100.0).ok
    assert not fechamento.validar_pagamentos([("Pix", 50.0)], 0.0).ok


# ------------------------------------------------------------------ gravação
def test_fechamento_registra_venda_pagamentos_e_conclui(bd, dados):
    ag_id, produto_id, itens = _preparar(bd, dados, valor_servico=100.0,
                                         preco_produto=50.0, quantidade=2)
    resultado = fechamento.registrar(
        bd, ag_id, itens, 0.0, [("Pix", 100.0), ("Dinheiro", 100.0)], True, "Marina")

    assert resultado["servicos"] == 100.0
    assert resultado["produtos"] == 100.0
    assert resultado["total"] == 200.0
    assert resultado["pago"] == 200.0
    assert resultado["troco"] == 0.0
    assert resultado["venda_id"]

    # atendimento concluído e venda gravada
    assert AgendamentoRepo(bd).obter(ag_id).status == "concluido"
    venda = VendaRepo(bd).obter(resultado["venda_id"])
    assert venda.total == 100.0
    assert venda.status == "recebido"
    assert ProdutoRepo(bd).obter(produto_id).estoque == 3

    # pagamentos divididos, um por forma
    pagamentos = FinanceiroRepo(bd).pagamentos_do_agendamento(ag_id)
    assert len(pagamentos) == 2
    assert {p.forma for p in pagamentos} == {"Pix", "Dinheiro"}
    assert all(p.venda_id == resultado["venda_id"] for p in pagamentos)


def test_fechamento_nao_conta_a_mesma_entrada_duas_vezes(bd, dados):
    """O caixa vem de `pagamentos`; a venda vinculada não é somada de novo."""
    ag_id, _, itens = _preparar(bd, dados, valor_servico=100.0,
                                preco_produto=50.0, quantidade=2)
    fechamento.registrar(bd, ag_id, itens, 0.0, [("Pix", 200.0)], True, "Marina")

    resumo = FinanceiroRepo(bd).resumo(HOJE if HOJE.weekday() < 6 else SEGUNDA,
                                       HOJE if HOJE.weekday() < 6 else SEGUNDA)
    assert resumo.receita == 200.0          # 100 de serviço + 100 de produto
    assert resumo.recebido == 200.0         # não 300
    assert resumo.receita_produtos == 100.0

    descricoes = [linha["descricao"] for linha in FinanceiroRepo(bd).lancamentos(20)]
    assert sum(1 for d in descricoes if d.startswith("Venda #")) == 0, \
        "venda com pagamento vinculado não deve aparecer duas vezes nos lançamentos"


def test_fechamento_sem_produtos_apenas_servico(bd, dados):
    ag_id, _, _ = _preparar(bd, dados, valor_servico=90.0)
    resultado = fechamento.registrar(bd, ag_id, [], 0.0, [("Dinheiro", 100.0)], True, "Marina")
    assert resultado["venda_id"] is None
    assert resultado["troco"] == 10.0
    assert AgendamentoRepo(bd).obter(ag_id).status == "concluido"
    assert FinanceiroRepo(bd).resumo(HOJE if HOJE.weekday() < 6 else SEGUNDA,
                                     HOJE if HOJE.weekday() < 6 else SEGUNDA).recebido == 100.0


def test_fechamento_recusa_pagamento_insuficiente(bd, dados):
    ag_id, _, itens = _preparar(bd, dados, valor_servico=100.0)
    with pytest.raises(ValueError) as erro:
        fechamento.registrar(bd, ag_id, itens, 0.0, [("Pix", 50.0)], True, "Marina")
    assert "Faltam" in str(erro.value)
    # nada foi gravado: o atendimento continua aberto
    assert AgendamentoRepo(bd).obter(ag_id).status != "concluido"
    assert FinanceiroRepo(bd).pagamentos_do_agendamento(ag_id) == []


def test_fechamento_atendimento_inexistente(bd):
    with pytest.raises(ValueError):
        fechamento.registrar(bd, 99999, [], 0.0, [("Pix", 10.0)], True, "Marina")


def test_fechamento_grava_troco_na_venda(bd, dados):
    ag_id, _, itens = _preparar(bd, dados, valor_servico=50.0,
                                preco_produto=50.0, quantidade=1)
    resultado = fechamento.registrar(bd, ag_id, itens, 0.0, [("Dinheiro", 150.0)], True, "Marina")
    assert resultado["troco"] == 50.0
    assert VendaRepo(bd).obter(resultado["venda_id"]).troco == 50.0


def test_fechamento_registra_auditoria(bd, dados):
    from app.db.repositories import AuditoriaRepo

    ag_id, _, itens = _preparar(bd, dados)
    fechamento.registrar(bd, ag_id, itens, 0.0, [("Pix", 200.0)], True, "Marina")
    registro = AuditoriaRepo(bd).ultimos(1)[0]
    assert registro["entidade"] == "fechamento"
    assert registro["acao"] == "registrar"
    assert "Pix 200.00" in registro["dados"]


def test_fechamento_respeita_autorizacao_de_desconto(bd, dados):
    """O fechamento usa as mesmas regras do PDV para desconto e estoque."""
    ag_id, _, itens = _preparar(bd, dados, valor_servico=100.0, estoque=1, quantidade=3)
    validacao = regras_pdv.validar(bd, itens, 0.0, 150.0)
    assert validacao.ok and validacao.exige_autorizacao       # estoque insuficiente

    regras_pdv.salvar_configuracao(bd, politica_estoque=regras_pdv.POLITICA_BLOQUEAR)
    bloqueado = regras_pdv.validar(bd, itens, 0.0, 150.0)
    assert not bloqueado.ok
    regras_pdv.salvar_configuracao(bd, politica_estoque=regras_pdv.POLITICA_AUTORIZAR)


def test_resumo_do_dia_para_conferencia_de_caixa(bd, dados):
    ag_id, _, itens = _preparar(bd, dados, valor_servico=100.0,
                                preco_produto=50.0, quantidade=2)
    fechamento.registrar(bd, ag_id, itens, 0.0,
                         [("Dinheiro", 150.0), ("Pix", 100.0)], True, "Marina")
    conferencia = fechamento.resumo_do_dia(bd, HOJE if HOJE.weekday() < 6 else SEGUNDA)
    assert conferencia["recebido"] == 250.0
    assert conferencia["troco"] == 50.0
    formas = {linha["forma"]: linha["total"] for linha in conferencia["formas"]}
    assert formas["Dinheiro"] == 150.0 and formas["Pix"] == 100.0


# ------------------------------------------------------------------ comprovante
def test_comprovante_da_venda(bd, dados):
    from app.services import impressao

    ag_id, _, itens = _preparar(bd, dados, valor_servico=100.0,
                                preco_produto=50.0, quantidade=2)
    resultado = fechamento.registrar(bd, ag_id, itens, 10.0, [("Dinheiro", 200.0)], True, "Marina")
    venda = VendaRepo(bd).obter(resultado["venda_id"])
    html = impressao.recibo_venda_html(venda, {"nome": "Estúdio Bella"})
    assert "Comprovante de venda" in html
    assert "Estúdio Bella" in html
    assert "Pomada" in html
    assert "R$ 90,00" in html        # 2 x 50 - 10 de desconto
    assert "R$ 10,00" in html        # troco de 200 - 190
    assert "não fiscal" in html


def test_comprovante_de_venda_pendente(bd):
    from app.services import impressao

    produto_id = ProdutoRepo(bd).salvar(Produto(nome="Cera", preco_custo=5, preco_venda=30))
    EstoqueRepo(bd).movimentar(produto_id, "entrada", 3)
    venda_id = VendaRepo(bd).registrar(
        Venda(data=HOJE.isoformat(), status="pendente"),
        [VendaItem(produto_id=produto_id, descricao="Cera", quantidade=1, preco_unitario=30)])
    html = impressao.recibo_venda_html(VendaRepo(bd).obter(venda_id), {"nome": "Estúdio"})
    assert "A receber" in html
