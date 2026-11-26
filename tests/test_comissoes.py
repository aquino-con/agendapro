# -*- coding: utf-8 -*-
"""Testes de comissões: percentuais separados para serviços e produtos."""
from datetime import date, datetime, time, timedelta

import pytest

from app.db.repositories import (
    AgendamentoRepo, AuditoriaRepo, EstoqueRepo, ProfissionalRepo, ProdutoRepo, VendaRepo,
)
from app.domain import agenda
from app.domain.models import Produto, Profissional, Venda, VendaItem
from app.services import comissoes, fechamento, impressao

HOJE = date.today()
DIA = HOJE if HOJE.weekday() < 6 else HOJE + timedelta(days=(7 - HOJE.weekday()) % 7)


def _montar(bd):
    """Um profissional (30% serviço / 10% produto), um cliente e um produto em estoque."""
    profissional_id = ProfissionalRepo(bd).salvar(Profissional(
        nome="Juliana Reis", cargo="Cabeleireira", cor="#6D4AFF",
        comissao_pct=30.0, comissao_produtos_pct=10.0))
    cliente_id = int(bd.executar(
        "INSERT INTO clientes (nome, telefone) VALUES ('Marina Alves','(11) 98812-4477')"))
    produto_id = ProdutoRepo(bd).salvar(
        Produto(nome="Pomada", preco_custo=10.0, preco_venda=50.0))
    EstoqueRepo(bd).movimentar(produto_id, "entrada", 20)
    return profissional_id, cliente_id, produto_id


def _atendimento(bd, profissional_id, cliente_id, inicio_hora, valor=100.0, status="concluido"):
    inicio = datetime.combine(DIA, time(inicio_hora, 0))
    ok, mensagem, ag_id = agenda.agendar(cliente_id, profissional_id, None, inicio, 30, valor, bd=bd)
    assert ok, mensagem
    if status != "agendado":
        assert agenda.alterar_status(ag_id, status, bd)[0]
    return ag_id


# ------------------------------------------------------------------ cálculo
def test_comissao_de_servico_concluido(bd):
    profissional_id, cliente_id, _ = _montar(bd)
    _atendimento(bd, profissional_id, cliente_id, 9, valor=200.0)

    resumo = comissoes.fechamento(bd, DIA, DIA)
    linha = resumo.profissionais[0]
    assert linha.atendimentos == 1
    assert linha.receita_servicos == 200.0
    assert linha.comissao_servicos == 60.0        # 30%
    assert linha.comissao_produtos == 0.0
    assert linha.total_comissao == 60.0
    assert resumo.total_comissao == 60.0
    assert resumo.receita_total == 200.0


def test_apenas_atendimento_concluido_comissiona(bd):
    profissional_id, cliente_id, _ = _montar(bd)
    _atendimento(bd, profissional_id, cliente_id, 9, valor=100.0, status="agendado")
    _atendimento(bd, profissional_id, cliente_id, 10, valor=100.0, status="confirmado")
    _atendimento(bd, profissional_id, cliente_id, 11, valor=100.0, status="concluido")

    resumo = comissoes.fechamento(bd, DIA, DIA)
    linha = resumo.profissionais[0]
    assert linha.atendimentos == 1
    assert linha.receita_servicos == 100.0
    assert linha.comissao_servicos == 30.0


def test_atendimento_cancelado_nao_comissiona(bd):
    profissional_id, cliente_id, _ = _montar(bd)
    # cancelar só é possível antes de concluir (o agendado vira cancelado)
    ag_id = _atendimento(bd, profissional_id, cliente_id, 9, valor=100.0, status="agendado")
    assert agenda.alterar_status(ag_id, "cancelado", bd)[0]
    linha = comissoes.fechamento(bd, DIA, DIA).profissionais[0]
    assert linha.atendimentos == 0 and linha.comissao_servicos == 0.0


def test_atendimento_concluido_nao_pode_ser_cancelado(bd):
    """Regra de negócio: concluído não volta atrás sem reabrir o atendimento."""
    profissional_id, cliente_id, _ = _montar(bd)
    ag_id = _atendimento(bd, profissional_id, cliente_id, 9, valor=100.0)
    ok, mensagem = agenda.alterar_status(ag_id, "cancelado", bd)
    assert not ok and "concluido" in mensagem
    # continua comissionando, porque segue concluído
    assert comissoes.fechamento(bd, DIA, DIA).profissionais[0].comissao_servicos == 30.0


def test_comissao_de_produto_do_atendimento(bd):
    profissional_id, cliente_id, produto_id = _montar(bd)
    ag_id = _atendimento(bd, profissional_id, cliente_id, 9, valor=100.0)
    VendaRepo(bd).registrar(
        Venda(agendamento_id=ag_id, cliente_id=cliente_id, data=DIA.isoformat()),
        [VendaItem(produto_id=produto_id, descricao="Pomada", quantidade=2,
                   preco_unitario=50.0)])

    linha = comissoes.fechamento(bd, DIA, DIA).profissionais[0]
    assert linha.receita_produtos == 100.0
    assert linha.comissao_produtos == 10.0        # 10%
    assert linha.comissao_servicos == 30.0        # 30% de 100
    assert linha.total_comissao == 40.0
    assert linha.percentual_efetivo == 20.0       # 40 / 200


def test_venda_de_balcao_sem_atendimento_nao_comissiona(bd):
    profissional_id, cliente_id, produto_id = _montar(bd)
    VendaRepo(bd).registrar(
        Venda(data=DIA.isoformat()),
        [VendaItem(produto_id=produto_id, descricao="Pomada", quantidade=1,
                   preco_unitario=50.0)])
    linha = comissoes.fechamento(bd, DIA, DIA).profissionais[0]
    assert linha.vendas == 0
    assert linha.receita_produtos == 0.0
    assert linha.total_comissao == 0.0


def test_venda_cancelada_sai_da_comissao(bd):
    profissional_id, cliente_id, produto_id = _montar(bd)
    ag_id = _atendimento(bd, profissional_id, cliente_id, 9, valor=100.0)
    venda_id = VendaRepo(bd).registrar(
        Venda(agendamento_id=ag_id, cliente_id=cliente_id, data=DIA.isoformat()),
        [VendaItem(produto_id=produto_id, descricao="Pomada", quantidade=2,
                   preco_unitario=50.0)])
    assert comissoes.fechamento(bd, DIA, DIA).profissionais[0].comissao_produtos == 10.0

    VendaRepo(bd).cancelar(venda_id)
    assert comissoes.fechamento(bd, DIA, DIA).profissionais[0].comissao_produtos == 0.0


def test_percentual_de_produto_zerado(bd):
    profissional_id = ProfissionalRepo(bd).salvar(Profissional(
        nome="Carlos Mendes", cargo="Barbeiro", comissao_pct=50.0, comissao_produtos_pct=0.0))
    cliente_id = int(bd.executar("INSERT INTO clientes (nome) VALUES ('Ana')"))
    produto_id = ProdutoRepo(bd).salvar(Produto(nome="Cera", preco_custo=5, preco_venda=40))
    EstoqueRepo(bd).movimentar(produto_id, "entrada", 5)
    ag_id = _atendimento(bd, profissional_id, cliente_id, 9, valor=80.0)
    VendaRepo(bd).registrar(
        Venda(agendamento_id=ag_id, data=DIA.isoformat()),
        [VendaItem(produto_id=produto_id, descricao="Cera", quantidade=1, preco_unitario=40)])

    linha = comissoes.fechamento(bd, DIA, DIA).profissionais[0]
    assert linha.comissao_servicos == 40.0
    assert linha.comissao_produtos == 0.0
    assert "Carlos Mendes" in comissoes.sem_percentual_de_produto(bd)


def test_comissao_por_periodo(bd):
    profissional_id, cliente_id, _ = _montar(bd)
    _atendimento(bd, profissional_id, cliente_id, 9, valor=100.0)
    fora = comissoes.fechamento(bd, DIA + timedelta(days=10), DIA + timedelta(days=20))
    assert fora.total_comissao == 0.0
    dentro = comissoes.fechamento(bd, DIA - timedelta(days=1), DIA + timedelta(days=1))
    assert dentro.total_comissao == 30.0


def test_comissao_do_fechamento_unificado(bd):
    """Fechamento com serviço + produto gera as duas comissões na mesma hora."""
    profissional_id, cliente_id, produto_id = _montar(bd)
    ag_id = _atendimento(bd, profissional_id, cliente_id, 9, valor=100.0, status="agendado")
    resultado = fechamento.registrar(
        bd, ag_id,
        [VendaItem(produto_id=produto_id, descricao="Pomada", quantidade=2,
                   preco_unitario=50.0)],
        0.0, [("Pix", 200.0)], True, "Marina")

    linha = comissoes.fechamento(bd, DIA, DIA).profissionais[0]
    assert linha.atendimentos == 1
    assert linha.comissao_servicos == 30.0
    assert linha.receita_produtos == 100.0
    assert linha.comissao_produtos == 10.0
    assert linha.total_comissao == 40.0
    assert resultado["total"] == 200.0


def test_dois_profissionais_separados(bd):
    juliana, cliente_id, produto_id = _montar(bd)
    carlos = ProfissionalRepo(bd).salvar(Profissional(
        nome="Carlos Mendes", cargo="Barbeiro", comissao_pct=50.0, comissao_produtos_pct=20.0))
    _atendimento(bd, juliana, cliente_id, 9, valor=100.0)
    _atendimento(bd, carlos, cliente_id, 11, valor=200.0)

    resumo = comissoes.fechamento(bd, DIA, DIA)
    por_nome = {p.nome: p for p in resumo.profissionais}
    assert por_nome["Juliana Reis"].comissao_servicos == 30.0
    assert por_nome["Carlos Mendes"].comissao_servicos == 100.0
    assert resumo.total_comissao == 130.0
    assert resumo.profissionais[0].nome == "Carlos Mendes"   # ordenado por comissão


# ------------------------------------------------------------------ detalhe
def test_detalhe_lista_servicos_e_produtos(bd):
    profissional_id, cliente_id, produto_id = _montar(bd)
    ag_id = _atendimento(bd, profissional_id, cliente_id, 9, valor=100.0)
    VendaRepo(bd).registrar(
        Venda(agendamento_id=ag_id, cliente_id=cliente_id, data=DIA.isoformat()),
        [VendaItem(produto_id=produto_id, descricao="Pomada", quantidade=1,
                   preco_unitario=50.0)])

    lancamentos = comissoes.detalhe(bd, profissional_id, DIA, DIA)
    tipos = [item["tipo"] for item in lancamentos]
    assert tipos == ["servico", "produto"]
    assert lancamentos[0]["valor"] == 100.0
    assert lancamentos[1]["valor"] == 50.0
    assert "atendimento #" in lancamentos[0]["referencia"]
    assert "venda #" in lancamentos[1]["referencia"]


# ------------------------------------------------------------------ impressão
def test_folha_de_comissoes_em_html(bd):
    profissional_id, cliente_id, produto_id = _montar(bd)
    ag_id = _atendimento(bd, profissional_id, cliente_id, 9, valor=100.0)
    VendaRepo(bd).registrar(
        Venda(agendamento_id=ag_id, data=DIA.isoformat()),
        [VendaItem(produto_id=produto_id, descricao="Pomada", quantidade=2,
                   preco_unitario=50.0)])
    resumo = comissoes.fechamento(bd, DIA, DIA)
    html = impressao.folha_comissoes_html(resumo, {"nome": "Estúdio Bella"})
    assert "Folha de comissões" in html
    assert "Juliana Reis" in html
    assert "R$ 30,00" in html          # comissão de serviço
    assert "R$ 10,00" in html          # comissão de produto
    assert "R$ 40,00" in html          # total
    assert "não fiscal" in html


def test_conferencia_individual_em_html(bd):
    profissional_id, cliente_id, produto_id = _montar(bd)
    ag_id = _atendimento(bd, profissional_id, cliente_id, 9, valor=100.0)
    VendaRepo(bd).registrar(
        Venda(agendamento_id=ag_id, data=DIA.isoformat()),
        [VendaItem(produto_id=produto_id, descricao="Pomada", quantidade=2,
                   preco_unitario=50.0)])
    profissional = ProfissionalRepo(bd).obter(profissional_id)
    lancamentos = comissoes.detalhe(bd, profissional_id, DIA, DIA)
    html = impressao.detalhe_comissao_html(profissional, lancamentos, DIA, DIA,
                                           {"nome": "Estúdio Bella"})
    assert "Conferência de comissão" in html
    assert "Juliana Reis" in html
    assert "Comissão do período" in html


def test_gerar_pdf_da_folha(bd, tmp_path, aplicativo):
    profissional_id, cliente_id, _ = _montar(bd)
    _atendimento(bd, profissional_id, cliente_id, 9, valor=100.0)
    resumo = comissoes.fechamento(bd, DIA, DIA)
    destino = impressao.salvar_pdf(
        impressao.folha_comissoes_html(resumo, {"nome": "Estúdio"}), tmp_path / "comissoes.pdf")
    assert destino.exists() and destino.stat().st_size > 800
