# -*- coding: utf-8 -*-
"""Testes de lote e validade: entrada por lote, FEFO, bloqueio de vencido e baixa."""
from datetime import date, timedelta

import pytest

from app.db.repositories import AuditoriaRepo, EstoqueRepo, ProdutoRepo, VendaRepo
from app.domain.models import Produto, Venda, VendaItem
from app.services import lotes, pdv as regras_pdv

HOJE = date.today()
ONTEM = HOJE - timedelta(days=1)
EM_10_DIAS = HOJE + timedelta(days=10)
EM_60_DIAS = HOJE + timedelta(days=60)


def _produto_com_validade(bd, nome="Coloração 60g", venda=50.0, custo=20.0):
    return ProdutoRepo(bd).salvar(Produto(
        nome=nome, preco_custo=custo, preco_venda=venda, controla_validade=1))


def _produto_simples(bd, nome="Cera", venda=30.0):
    return ProdutoRepo(bd).salvar(Produto(nome=nome, preco_custo=5.0, preco_venda=venda))


# ------------------------------------------------------------------ entrada por lote
def test_entrada_por_lote_soma_saldo(bd):
    produto_id = _produto_com_validade(bd)
    lotes.entrada(bd, produto_id, 10, "L-001", EM_60_DIAS.isoformat(), "Compra")
    lotes.entrada(bd, produto_id, 5, "L-002", EM_10_DIAS.isoformat(), "Compra")

    registrados = lotes.listar(bd, produto_id)
    assert [l.lote for l in registrados] == ["L-002", "L-001"]      # mais próximo primeiro
    assert ProdutoRepo(bd).obter(produto_id).estoque == 15
    assert lotes.conferir_saldo(bd, produto_id)["confere"] is True


def test_entrada_do_mesmo_lote_acumula(bd):
    produto_id = _produto_com_validade(bd)
    lotes.entrada(bd, produto_id, 10, "L-001", EM_60_DIAS.isoformat())
    lotes.entrada(bd, produto_id, 4, "L-001", EM_60_DIAS.isoformat())
    registrados = lotes.listar(bd, produto_id)
    assert len(registrados) == 1 and registrados[0].quantidade == 14


def test_entrada_com_validade_invalida(bd):
    produto_id = _produto_com_validade(bd)
    with pytest.raises(ValueError):
        lotes.entrada(bd, produto_id, 5, "L-1", "31/12/2030")
    with pytest.raises(ValueError):
        lotes.entrada(bd, produto_id, 0, "L-1", EM_60_DIAS.isoformat())


def test_lote_sem_validade_vai_para_o_fim_da_fila(bd):
    produto_id = _produto_com_validade(bd)
    lotes.entrada(bd, produto_id, 5, "SEM-VAL", "")
    lotes.entrada(bd, produto_id, 5, "COM-VAL", EM_60_DIAS.isoformat())
    assert [l.lote for l in lotes.listar(bd, produto_id)] == ["COM-VAL", "SEM-VAL"]


# ------------------------------------------------------------------ consumo FEFO
def test_saida_consome_o_que_vence_primeiro(bd):
    produto_id = _produto_com_validade(bd)
    lotes.entrada(bd, produto_id, 5, "VENCE-ANTES", EM_10_DIAS.isoformat())
    lotes.entrada(bd, produto_id, 5, "VENCE-DEPOIS", EM_60_DIAS.isoformat())

    usados = lotes.consumir(bd, produto_id, 3, "Venda")
    assert len(usados) == 1
    assert usados[0]["lote"] == "VENCE-ANTES" and usados[0]["quantidade"] == 3

    saldos = {l.lote: l.quantidade for l in lotes.listar(bd, produto_id)}
    assert saldos == {"VENCE-ANTES": 2, "VENCE-DEPOIS": 5}
    assert ProdutoRepo(bd).obter(produto_id).estoque == 7


def test_saida_atravessa_lotes_na_ordem(bd):
    produto_id = _produto_com_validade(bd)
    lotes.entrada(bd, produto_id, 2, "L-1", EM_10_DIAS.isoformat())
    lotes.entrada(bd, produto_id, 5, "L-2", EM_60_DIAS.isoformat())

    usados = lotes.consumir(bd, produto_id, 4, "Venda")
    assert [(u["lote"], u["quantidade"]) for u in usados] == [("L-1", 2), ("L-2", 2)]
    saldos = {l.lote: l.quantidade for l in lotes.listar(bd, produto_id)}
    assert saldos == {"L-1": 0, "L-2": 3}
    assert ProdutoRepo(bd).obter(produto_id).estoque == 3


def test_saida_registra_movimento_por_lote(bd):
    produto_id = _produto_com_validade(bd)
    lotes.entrada(bd, produto_id, 5, "L-1", EM_60_DIAS.isoformat())
    lotes.consumir(bd, produto_id, 2, "Venda de balcão")

    movimentos = EstoqueRepo(bd).historico(produto_id)
    saida = [m for m in movimentos if m.tipo == "saida"]
    assert saida and saida[0].quantidade == -2
    assert saida[0].lote_id is not None
    assert saida[0].saldo_apos == 3


# ------------------------------------------------------------------ vencidos
def test_saida_de_lote_vencido_e_bloqueada(bd):
    produto_id = _produto_com_validade(bd)
    lotes.entrada(bd, produto_id, 5, "VENCIDO", ONTEM.isoformat())
    with pytest.raises(ValueError) as erro:
        lotes.consumir(bd, produto_id, 1, "Venda")
    assert "vencidas" in str(erro.value)
    # nada foi baixado
    assert lotes.disponivel_vencido(bd, produto_id) == 5
    assert ProdutoRepo(bd).obter(produto_id).estoque == 5


def test_saida_usa_apenas_o_nao_vencido(bd):
    produto_id = _produto_com_validade(bd)
    lotes.entrada(bd, produto_id, 5, "VENCIDO", ONTEM.isoformat())
    lotes.entrada(bd, produto_id, 3, "BOM", EM_60_DIAS.isoformat())

    usados = lotes.consumir(bd, produto_id, 3, "Venda")
    assert usados[0]["lote"] == "BOM"
    assert lotes.disponivel_valido(bd, produto_id) == 0
    assert lotes.disponivel_vencido(bd, produto_id) == 5


def test_venda_de_produto_vencido_e_recusada_pelo_pdv(bd):
    produto_id = _produto_com_validade(bd)
    lotes.entrada(bd, produto_id, 4, "VENCIDO", ONTEM.isoformat())
    itens = [VendaItem(produto_id=produto_id, descricao="Coloração", quantidade=1,
                       preco_unitario=50.0)]

    resultado = regras_pdv.validar(bd, itens, 0.0)
    assert resultado.ok is False
    assert resultado.titulo == "Produto vencido"
    assert resultado.exige_autorizacao is False          # bloqueio fixo, sem autorização
    assert any("vencidas" in d for d in resultado.detalhes)

    # nem a política mais permissiva libera venda de vencido
    regras_pdv.salvar_configuracao(bd, politica_estoque=regras_pdv.POLITICA_PERMITIR)
    assert regras_pdv.validar(bd, itens, 0.0).ok is False
    regras_pdv.salvar_configuracao(bd, politica_estoque=regras_pdv.POLITICA_AUTORIZAR)


def test_venda_com_lote_valido_passa(bd):
    produto_id = _produto_com_validade(bd)
    lotes.entrada(bd, produto_id, 4, "BOM", EM_60_DIAS.isoformat())
    itens = [VendaItem(produto_id=produto_id, descricao="Coloração", quantidade=2,
                       preco_unitario=50.0)]
    resultado = regras_pdv.validar(bd, itens, 0.0)
    assert resultado.ok and not resultado.exige_autorizacao


def test_registrar_venda_baixa_do_lote_certo(bd):
    produto_id = _produto_com_validade(bd)
    lotes.entrada(bd, produto_id, 2, "VENCE-ANTES", EM_10_DIAS.isoformat())
    lotes.entrada(bd, produto_id, 5, "VENCE-DEPOIS", EM_60_DIAS.isoformat())
    venda_id = VendaRepo(bd).registrar(
        Venda(data=HOJE.isoformat()),
        [VendaItem(produto_id=produto_id, descricao="Coloração", quantidade=3,
                   preco_unitario=50.0)])
    assert venda_id
    saldos = {l.lote: l.quantidade for l in lotes.listar(bd, produto_id)}
    assert saldos == {"VENCE-ANTES": 0, "VENCE-DEPOIS": 4}
    assert ProdutoRepo(bd).obter(produto_id).estoque == 4


def test_venda_recusada_nao_altera_estoque(bd):
    produto_id = _produto_com_validade(bd)
    lotes.entrada(bd, produto_id, 3, "VENCIDO", ONTEM.isoformat())
    with pytest.raises(ValueError):
        VendaRepo(bd).registrar(
            Venda(data=HOJE.isoformat()),
            [VendaItem(produto_id=produto_id, descricao="Coloração", quantidade=1,
                       preco_unitario=50.0)])
    assert ProdutoRepo(bd).obter(produto_id).estoque == 3
    assert VendaRepo(bd).resumo(HOJE, HOJE)["quantidade"] == 0


# ------------------------------------------------------------------ baixa e ajuste
def test_dar_baixa_nos_vencidos(bd):
    produto_id = _produto_com_validade(bd)
    lotes.entrada(bd, produto_id, 5, "VENCIDO", ONTEM.isoformat())
    lotes.entrada(bd, produto_id, 3, "BOM", EM_60_DIAS.isoformat())

    resultado = lotes.dar_baixa_vencidos(bd, produto_id, "Perda", "Marina")
    assert resultado == {"lotes": 1, "unidades": 5.0}
    assert lotes.disponivel_vencido(bd, produto_id) == 0
    assert lotes.disponivel_valido(bd, produto_id) == 3
    assert ProdutoRepo(bd).obter(produto_id).estoque == 3

    registro = AuditoriaRepo(bd).ultimos(1)[0]
    assert registro["acao"] == "baixa_vencidos"
    assert "5" in registro["dados"]

    # agora a venda pode acontecer
    itens = [VendaItem(produto_id=produto_id, descricao="Coloração", quantidade=2,
                       preco_unitario=50.0)]
    assert regras_pdv.validar(bd, itens, 0.0).ok


def test_ajuste_de_lote(bd):
    produto_id = _produto_com_validade(bd)
    lotes.entrada(bd, produto_id, 10, "L-1", EM_60_DIAS.isoformat())
    lote = lotes.listar(bd, produto_id)[0]

    lotes.ajustar(bd, produto_id, int(lote.id), 7, "Contagem física")
    assert lotes.listar(bd, produto_id)[0].quantidade == 7
    assert ProdutoRepo(bd).obter(produto_id).estoque == 7
    assert lotes.conferir_saldo(bd, produto_id)["confere"] is True

    with pytest.raises(ValueError):
        lotes.ajustar(bd, produto_id, int(lote.id), -1)
    with pytest.raises(ValueError):
        lotes.ajustar(bd, produto_id, 99999, 1)


# ------------------------------------------------------------------ produtos sem lote
def test_produto_sem_controle_nao_usa_lotes(bd):
    produto_id = _produto_simples(bd)
    EstoqueRepo(bd).movimentar(produto_id, "entrada", 10)
    EstoqueRepo(bd).movimentar(produto_id, "saida", 4)
    assert ProdutoRepo(bd).obter(produto_id).estoque == 6
    assert lotes.listar(bd, produto_id) == []
    # o disponível válido é o próprio saldo
    assert lotes.disponivel_valido(bd, produto_id) == 6


def test_ativar_controle_cria_lote_inicial(bd):
    produto_id = _produto_simples(bd)
    EstoqueRepo(bd).movimentar(produto_id, "entrada", 8)
    lotes.ativar_controle(bd, produto_id, True)

    registrados = lotes.listar(bd, produto_id)
    assert len(registrados) == 1
    assert registrados[0].quantidade == 8 and registrados[0].lote == "saldo inicial"
    assert ProdutoRepo(bd).obter(produto_id).controla_validade == 1
    assert lotes.conferir_saldo(bd, produto_id)["confere"] is True


def test_ajuste_em_produto_com_lote_exige_lote(bd):
    produto_id = _produto_com_validade(bd)
    lotes.entrada(bd, produto_id, 5, "L-1", EM_60_DIAS.isoformat())
    with pytest.raises(ValueError) as erro:
        EstoqueRepo(bd).movimentar(produto_id, "ajuste", 3)
    assert "lote" in str(erro.value).lower()


# ------------------------------------------------------------------ alertas
def test_resumo_de_validade(bd):
    a = _produto_com_validade(bd, nome="Tinta A", custo=10.0)
    b = _produto_com_validade(bd, nome="Tinta B", custo=20.0)
    lotes.entrada(bd, a, 3, "VENCIDO", ONTEM.isoformat())
    lotes.entrada(bd, b, 2, "VENCE", EM_10_DIAS.isoformat())
    lotes.entrada(bd, a, 5, "OK", EM_60_DIAS.isoformat())

    resumo = lotes.resumo_validade(bd, 30)
    assert resumo["vencidos"] == 1
    assert resumo["vencendo"] == 1
    assert resumo["unidades_vencidas"] == 3
    assert resumo["valor_vencido"] == 30.0        # 3 x R$ 10 de custo
    assert len(resumo["lotes"]) == 2


def test_a_vencer_pode_ignorar_vencidos(bd):
    produto_id = _produto_com_validade(bd)
    lotes.entrada(bd, produto_id, 3, "VENCIDO", ONTEM.isoformat())
    lotes.entrada(bd, produto_id, 2, "VENCE", EM_10_DIAS.isoformat())
    assert len(lotes.a_vencer(bd, 30, incluir_vencidos=True)) == 2
    assert len(lotes.a_vencer(bd, 30, incluir_vencidos=False)) == 1


def test_situacao_do_lote(bd):
    produto_id = _produto_com_validade(bd)
    lotes.entrada(bd, produto_id, 1, "VENCIDO", ONTEM.isoformat())
    lotes.entrada(bd, produto_id, 1, "VENCE", EM_10_DIAS.isoformat())
    lotes.entrada(bd, produto_id, 1, "OK", EM_60_DIAS.isoformat())
    lotes.entrada(bd, produto_id, 1, "SEM", "")
    situacoes = {l.lote: l.situacao(alerta_dias=30) for l in lotes.listar(bd, produto_id)}
    assert situacoes["VENCIDO"] == "vencido"
    assert situacoes["VENCE"] == "vence em breve"
    assert situacoes["OK"] == "ok"
    assert situacoes["SEM"] == "sem validade"
