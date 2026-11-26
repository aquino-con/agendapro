# -*- coding: utf-8 -*-
"""Testes de kits e combos: composição, disponibilidade, baixa e devolução."""
from datetime import date, timedelta

import pytest

from app.db.repositories import (
    EstoqueRepo, KitRepo, ProdutoRepo, VendaRepo,
)
from app.domain.models import Kit, KitItem, Produto, Venda, VendaItem
from app.services import kits, lotes, pdv as regras_pdv

HOJE = date.today()
EM_60_DIAS = HOJE + timedelta(days=60)
ONTEM = HOJE - timedelta(days=1)


def _produto(bd, nome, custo=10.0, venda=40.0, estoque=10, controla_validade=0):
    produto_id = ProdutoRepo(bd).salvar(Produto(
        nome=nome, preco_custo=custo, preco_venda=venda, controla_validade=controla_validade))
    if estoque:
        EstoqueRepo(bd).movimentar(produto_id, "entrada", estoque, "Compra inicial")
    return produto_id


def _kit(bd, nome="Kit barba completa", preco=100.0, itens=None):
    itens = itens or []
    return KitRepo(bd).salvar(Kit(nome=nome, preco=preco, descricao="Combo", itens=itens))


# ------------------------------------------------------------------ composição
def test_kit_calcula_custo_margem_e_avulso(bd):
    shampoo = _produto(bd, "Shampoo", custo=20.0, venda=58.0)
    pomada = _produto(bd, "Pomada", custo=18.0, venda=45.0)
    kit_id = _kit(bd, preco=90.0, itens=[
        KitItem(produto_id=shampoo, quantidade=1),
        KitItem(produto_id=pomada, quantidade=2)])

    kit = KitRepo(bd).obter(kit_id)
    assert kit.componentes == 2
    assert kit.custo == 56.0                  # 20 + 2 x 18
    assert kit.preco_avulso == 148.0          # 58 + 2 x 45
    assert kit.margem == 34.0                 # 90 - 56
    assert kit.margem_pct == 37.8
    assert kit.economia == 58.0               # 148 - 90
    assert [i.produto_nome for i in kit.itens] == ["Pomada", "Shampoo"]


def test_kit_sem_componentes_nao_e_vendavel(bd):
    kit_id = _kit(bd, itens=[])
    analise = kits.analisar(bd, kit_id, 1)
    assert analise["ok"] is False
    assert "não tem componentes" in analise["mensagem"]


def test_disponibilidade_e_o_menor_componente(bd):
    a = _produto(bd, "Shampoo", estoque=10)
    b = _produto(bd, "Pomada", estoque=5)
    kit_id = _kit(bd, itens=[KitItem(produto_id=a, quantidade=2),
                             KitItem(produto_id=b, quantidade=1)])
    # 10//2 = 5 kits pelo shampoo, 5//1 = 5 pela pomada
    assert kits.disponiveis(bd, kit_id) == 5

    EstoqueRepo(bd).movimentar(b, "saida", 4)      # sobra 1 pomada
    assert kits.disponiveis(bd, kit_id) == 1


def test_kit_e_atualizado_trocando_componentes(bd):
    a = _produto(bd, "Shampoo")
    b = _produto(bd, "Pomada")
    kit_id = _kit(bd, itens=[KitItem(produto_id=a, quantidade=1)])
    assert [i.produto_id for i in KitRepo(bd).obter(kit_id).itens] == [a]

    kit = KitRepo(bd).obter(kit_id)
    kit.itens = [KitItem(produto_id=b, quantidade=3)]
    KitRepo(bd).salvar(kit)
    itens = KitRepo(bd).obter(kit_id).itens
    assert [(i.produto_id, i.quantidade) for i in itens] == [(b, 3)]


def test_kit_desativado_sai_da_lista(bd):
    kit_id = _kit(bd, itens=[KitItem(produto_id=_produto(bd, "Cera"), quantidade=1)])
    assert len(KitRepo(bd).listar()) == 1
    KitRepo(bd).excluir(kit_id)
    assert KitRepo(bd).listar() == []
    assert KitRepo(bd).obter(kit_id).ativo == 0


def test_produto_de_kit_nao_pode_ser_apagado(bd):
    produto_id = _produto(bd, "Shampoo")
    _kit(bd, itens=[KitItem(produto_id=produto_id, quantidade=1)])
    with pytest.raises(Exception):
        bd.executar("DELETE FROM produtos WHERE id=?", (produto_id,))


# ------------------------------------------------------------------ venda de kit
def test_venda_de_kit_baixa_componentes(bd):
    shampoo = _produto(bd, "Shampoo", estoque=10)
    pomada = _produto(bd, "Pomada", estoque=8)
    kit_id = _kit(bd, preco=90.0, itens=[KitItem(produto_id=shampoo, quantidade=1),
                                         KitItem(produto_id=pomada, quantidade=2)])

    venda_id = VendaRepo(bd).registrar(
        Venda(data=HOJE.isoformat()),
        [VendaItem(kit_id=kit_id, descricao="Kit barba completa", quantidade=2,
                   preco_unitario=90.0)])

    venda = VendaRepo(bd).obter(venda_id)
    assert venda.total == 180.0
    assert len(venda.itens) == 1 and venda.itens[0].eh_kit
    assert ProdutoRepo(bd).obter(shampoo).estoque == 8      # -2
    assert ProdutoRepo(bd).obter(pomada).estoque == 4       # -4
    # 8 shampoos permitiriam 8 kits, mas só 4 pomadas permitem 2
    assert kits.disponiveis(bd, kit_id) == 2


def test_kit_incompleto_e_recusado_pelo_pdv(bd):
    a = _produto(bd, "Shampoo", estoque=1)
    b = _produto(bd, "Pomada", estoque=10)
    kit_id = _kit(bd, itens=[KitItem(produto_id=a, quantidade=2),
                             KitItem(produto_id=b, quantidade=1)])
    itens = [VendaItem(kit_id=kit_id, descricao="Kit", quantidade=1, preco_unitario=90.0)]

    resultado = regras_pdv.validar(bd, itens, 0.0)
    assert resultado.ok is False
    assert resultado.titulo == "Kit incompleto"
    assert resultado.exige_autorizacao is False
    assert any("Shampoo" in d and "precisa de 2" in d for d in resultado.detalhes)

    # nem com a política mais permissiva o kit é montado sem componentes
    regras_pdv.salvar_configuracao(bd, politica_estoque=regras_pdv.POLITICA_PERMITIR)
    assert regras_pdv.validar(bd, itens, 0.0).ok is False
    regras_pdv.salvar_configuracao(bd, politica_estoque=regras_pdv.POLITICA_AUTORIZAR)


def test_venda_de_kit_recusada_nao_altera_estoque(bd):
    a = _produto(bd, "Shampoo", estoque=1)
    kit_id = _kit(bd, itens=[KitItem(produto_id=a, quantidade=3)])
    with pytest.raises(ValueError) as erro:
        VendaRepo(bd).registrar(Venda(data=HOJE.isoformat()),
                                [VendaItem(kit_id=kit_id, descricao="Kit", quantidade=1,
                                           preco_unitario=90.0)])
    assert "precisa de 3" in str(erro.value)
    assert ProdutoRepo(bd).obter(a).estoque == 1
    assert VendaRepo(bd).resumo(HOJE, HOJE)["quantidade"] == 0


def test_kit_com_lote_respeita_fefo(bd):
    componente = _produto(bd, "Máscara", controla_validade=1, estoque=0)
    lotes.entrada(bd, componente, 2, "VENCE-ANTES", (HOJE + timedelta(days=5)).isoformat())
    lotes.entrada(bd, componente, 5, "VENCE-DEPOIS", EM_60_DIAS.isoformat())
    kit_id = _kit(bd, itens=[KitItem(produto_id=componente, quantidade=1)])

    VendaRepo(bd).registrar(Venda(data=HOJE.isoformat()),
                            [VendaItem(kit_id=kit_id, descricao="Kit", quantidade=3,
                                       preco_unitario=90.0)])
    saldos = {l.lote: l.quantidade for l in lotes.listar(bd, componente)}
    assert saldos == {"VENCE-ANTES": 0, "VENCE-DEPOIS": 4}


def test_kit_com_componente_vencido_e_recusado(bd):
    componente = _produto(bd, "Máscara", controla_validade=1, estoque=0)
    lotes.entrada(bd, componente, 3, "VENCIDO", ONTEM.isoformat())
    kit_id = _kit(bd, itens=[KitItem(produto_id=componente, quantidade=1)])
    itens = [VendaItem(kit_id=kit_id, descricao="Kit", quantidade=1, preco_unitario=90.0)]

    # o próprio componente está vencido: o kit não pode ser montado
    assert kits.analisar(bd, kit_id, 1)["ok"] is False
    assert regras_pdv.validar(bd, itens, 0.0).ok is False


def test_cancelamento_de_kit_devolve_componentes(bd):
    a = _produto(bd, "Shampoo", estoque=10)
    b = _produto(bd, "Pomada", estoque=6)
    kit_id = _kit(bd, itens=[KitItem(produto_id=a, quantidade=1),
                             KitItem(produto_id=b, quantidade=2)])
    venda_id = VendaRepo(bd).registrar(
        Venda(data=HOJE.isoformat()),
        [VendaItem(kit_id=kit_id, descricao="Kit", quantidade=2, preco_unitario=90.0)])
    assert ProdutoRepo(bd).obter(a).estoque == 8
    assert ProdutoRepo(bd).obter(b).estoque == 2

    VendaRepo(bd).cancelar(venda_id)
    assert ProdutoRepo(bd).obter(a).estoque == 10
    assert ProdutoRepo(bd).obter(b).estoque == 6
    assert VendaRepo(bd).obter(venda_id).status == "cancelado"


def test_cancelamento_de_kit_com_lote_volta_ao_mesmo_lote(bd):
    componente = _produto(bd, "Máscara", controla_validade=1, estoque=0)
    lotes.entrada(bd, componente, 2, "VENCE-ANTES", (HOJE + timedelta(days=5)).isoformat())
    lotes.entrada(bd, componente, 5, "VENCE-DEPOIS", EM_60_DIAS.isoformat())
    kit_id = _kit(bd, itens=[KitItem(produto_id=componente, quantidade=1)])

    venda_id = VendaRepo(bd).registrar(
        Venda(data=HOJE.isoformat()),
        [VendaItem(kit_id=kit_id, descricao="Kit", quantidade=3, preco_unitario=90.0)])
    assert {l.lote: l.quantidade for l in lotes.listar(bd, componente)} == {
        "VENCE-ANTES": 0, "VENCE-DEPOIS": 4}

    VendaRepo(bd).cancelar(venda_id)
    # devolve exatamente para o lote de origem, preservando a validade
    assert {l.lote: l.quantidade for l in lotes.listar(bd, componente)} == {
        "VENCE-ANTES": 2, "VENCE-DEPOIS": 5}


def test_edicao_de_venda_com_kit_ajusta_estoque(bd):
    a = _produto(bd, "Shampoo", estoque=10)
    kit_id = _kit(bd, itens=[KitItem(produto_id=a, quantidade=2)])
    repo = VendaRepo(bd)
    venda_id = repo.registrar(Venda(data=HOJE.isoformat()),
                              [VendaItem(kit_id=kit_id, descricao="Kit", quantidade=1,
                                         preco_unitario=90.0)])
    assert ProdutoRepo(bd).obter(a).estoque == 8

    venda = repo.obter(venda_id)
    repo.atualizar(venda_id, venda,
                   [VendaItem(kit_id=kit_id, descricao="Kit", quantidade=3,
                              preco_unitario=90.0)])
    assert ProdutoRepo(bd).obter(a).estoque == 4        # 10 - 6
    assert repo.obter(venda_id).total == 270.0


def test_venda_mista_de_produto_e_kit(bd):
    shampoo = _produto(bd, "Shampoo", estoque=10)
    pomada = _produto(bd, "Pomada", estoque=10)
    kit_id = _kit(bd, preco=90.0, itens=[KitItem(produto_id=pomada, quantidade=2)])

    venda_id = VendaRepo(bd).registrar(
        Venda(data=HOJE.isoformat()),
        [VendaItem(produto_id=shampoo, descricao="Shampoo", quantidade=1,
                   preco_unitario=58.0),
         VendaItem(kit_id=kit_id, descricao="Kit barba completa", quantidade=1,
                   preco_unitario=90.0)])
    venda = VendaRepo(bd).obter(venda_id)
    assert venda.total == 148.0
    assert ProdutoRepo(bd).obter(shampoo).estoque == 9
    assert ProdutoRepo(bd).obter(pomada).estoque == 8


# ------------------------------------------------------------------ busca e destaques
def test_busca_por_codigo_encontra_produto_e_kit(bd):
    produto_id = _produto(bd, "Pomada modeladora")
    kit_id = _kit(bd, nome="Kit hidratação", itens=[KitItem(produto_id=produto_id, quantidade=1)])

    tipo, item = regras_pdv.buscar_item("Pomada modeladora", bd)
    assert tipo == "produto" and item.id == produto_id

    tipo, item = regras_pdv.buscar_item("Kit hidratação", bd)
    assert tipo == "kit" and item.id == kit_id

    tipo, _ = regras_pdv.buscar_item("inexistente-xyz", bd)
    assert tipo is None

    # SKU continua tendo prioridade sobre nome de kit
    ProdutoRepo(bd).salvar(Produto(nome="Cera", sku="789", preco_custo=5, preco_venda=20))
    tipo, item = regras_pdv.buscar_item("789", bd)
    assert tipo == "produto" and item.sku == "789"


def test_kits_em_destaque_so_com_estoque(bd):
    a = _produto(bd, "Shampoo", estoque=10)
    b = _produto(bd, "Pomada", estoque=0)
    _kit(bd, nome="Kit completo", itens=[KitItem(produto_id=a, quantidade=1)])
    _kit(bd, nome="Kit sem estoque", itens=[KitItem(produto_id=b, quantidade=1)])

    destaques = regras_pdv.kits_em_destaque(bd, limite=4)
    assert [k.nome for k in destaques] == ["Kit completo"]


def test_mais_vendidos_inclui_kits(bd):
    a = _produto(bd, "Shampoo", estoque=10)
    kit_id = _kit(bd, nome="Kit top", itens=[KitItem(produto_id=a, quantidade=1)])
    VendaRepo(bd).registrar(Venda(data=HOJE.isoformat()),
                            [VendaItem(kit_id=kit_id, descricao="Kit top", quantidade=3,
                                       preco_unitario=90.0)])
    ranking = KitRepo(bd).mais_vendidos(HOJE, HOJE)
    assert ranking[0]["nome"] == "Kit top"
    assert ranking[0]["quantidade"] == 3
    assert ranking[0]["receita"] == 270.0


def test_comissao_conta_kit_como_produto(bd, dados):
    """O kit vendido no atendimento entra na comissão de produtos do profissional."""
    from app.db.repositories import ProfissionalRepo
    from app.domain import agenda
    from app.domain.models import Profissional
    from app.services import comissoes, fechamento

    from datetime import datetime, time

    profissional_id = ProfissionalRepo(bd).salvar(Profissional(
        nome="Juliana", comissao_pct=0.0, comissao_produtos_pct=10.0))
    dia = HOJE if HOJE.weekday() < 6 else HOJE + timedelta(days=(7 - HOJE.weekday()) % 7)
    cliente_id = int(bd.executar("INSERT INTO clientes (nome) VALUES ('Marina')"))
    _, _, ag_id = agenda.agendar(cliente_id, profissional_id, None,
                                 datetime.combine(dia, time(10, 0)), 30, 100.0, bd=bd)

    componente = _produto(bd, "Pomada", estoque=10)
    kit_id = _kit(bd, preco=90.0, itens=[KitItem(produto_id=componente, quantidade=1)])
    fechamento.registrar(bd, ag_id,
                         [VendaItem(kit_id=kit_id, descricao="Kit", quantidade=1,
                                    preco_unitario=90.0)],
                         0.0, [("Pix", 190.0)], True, "Marina")

    linha = comissoes.fechamento(bd, dia, dia).profissionais[0]
    assert linha.receita_produtos == 90.0
    assert linha.comissao_produtos == 9.0


def test_analise_de_custo_do_kit_no_carrinho(bd):
    a = _produto(bd, "Shampoo", custo=20.0, estoque=10)
    kit_id = _kit(bd, preco=90.0, itens=[KitItem(produto_id=a, quantidade=2)])
    itens = [VendaItem(kit_id=kit_id, descricao="Kit", quantidade=2, preco_unitario=90.0)]
    analise = regras_pdv.analisar_itens(itens, bd)
    assert analise["subtotal"] == 180.0
    assert analise["custo"] == 80.0          # 2 kits x (2 x 20)
    assert analise["kits_incompletos"] == []


# ------------------------------------------------------------------ venda suspensa
def test_suspender_e_retomar_carrinho(bd):
    from app.db.repositories import CarrinhoRepo

    a = _produto(bd, "Shampoo", estoque=10)
    kit_id = _kit(bd, preco=90.0, itens=[KitItem(produto_id=a, quantidade=1)])
    itens = [VendaItem(produto_id=a, descricao="Shampoo", quantidade=2,
                       preco_unitario=58.0),
             VendaItem(kit_id=kit_id, descricao="Kit barba", quantidade=1,
                       preco_unitario=90.0)]
    repo = CarrinhoRepo(bd)
    carrinho_id = repo.salvar(itens, descricao="Marina (foi buscar dinheiro)",
                              usuario="Marina")
    assert repo.quantidade() == 1

    listados = repo.listar()
    assert listados[0]["descricao"] == "Marina (foi buscar dinheiro)"
    assert listados[0]["total"] == 206.0          # 2 x 58 + 90
    assert listados[0]["linhas_carrinho"] == 2

    guardado = repo.obter(carrinho_id)
    assert len(guardado["itens_venda"]) == 2
    produto, kit = guardado["itens_venda"]
    assert produto.produto_id == a and produto.quantidade == 2
    assert kit.kit_id == kit_id and kit.eh_kit
    assert round(sum(i.subtotal for i in guardado["itens_venda"]), 2) == 206.0

    # nada foi baixado do estoque enquanto a venda está suspensa
    assert ProdutoRepo(bd).obter(a).estoque == 10

    repo.remover(carrinho_id)
    assert repo.quantidade() == 0
    assert repo.obter(carrinho_id) is None


def test_nao_suspende_carrinho_vazio(bd):
    from app.db.repositories import CarrinhoRepo

    with pytest.raises(ValueError):
        CarrinhoRepo(bd).salvar([], descricao="vazio")


def test_venda_suspensa_preserva_preco_negociado(bd):
    from app.db.repositories import CarrinhoRepo

    a = _produto(bd, "Shampoo", estoque=10)
    itens = [VendaItem(produto_id=a, descricao="Shampoo", quantidade=1,
                       preco_unitario=50.0, desconto=5.0)]
    carrinho_id = CarrinhoRepo(bd).salvar(itens, descricao="com desconto")
    guardado = CarrinhoRepo(bd).obter(carrinho_id)
    assert guardado["itens_venda"][0].preco_unitario == 50.0
    assert guardado["itens_venda"][0].desconto == 5.0
    assert guardado["total"] == 45.0
