# -*- coding: utf-8 -*-
"""Teste de fumaça da interface: abre telas e diálogos no modo offscreen.

Não valida aparência (isso é conferido nas capturas), mas garante que nenhuma
tela quebra ao abrir, trocar de página ou carregar dados.
"""
from __future__ import annotations

import os
from datetime import date

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if os.name == "nt" and os.path.isdir(r"C:\Windows\Fonts"):
    os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6.QtWidgets import QApplication  # noqa: E402

from app.db import migrations  # noqa: E402
from app.db.connection import Banco  # noqa: E402
from app.services import seed  # noqa: E402
from app import utils  # noqa: E402
from app.ui.dialogs import (  # noqa: E402
    DialogoAgendamento, DialogoBloqueio, DialogoCliente, DialogoDespesa,
    DialogoMovimentoEstoque, DialogoPagamento, DialogoProduto, DialogoProfissional,
    DialogoServico,
)
from app.ui.pdv import DialogoVenda, DialogoVendasDoDia  # noqa: E402
from app.ui.login import DialogoLogin  # noqa: E402
from app.ui.main_window import JanelaPrincipal  # noqa: E402

PAGINAS = ["dashboard", "agenda", "agendamentos", "clientes", "servicos", "produtos",
           "profissionais", "financeiro", "comissoes", "relatorios", "configuracoes"]


@pytest.fixture()
def janela(aplicativo, tmp_path):
    bd = Banco(tmp_path / "ui.db")
    migrations.inicializar(bd)
    seed.popular_demo(bd, forcar=True)
    janela = JanelaPrincipal(bd, {"nome": "Marina Ribeiro", "perfil": "Administradora"})
    janela.resize(1440, 900)
    yield janela
    janela.close()
    bd.fechar()


def test_troca_de_paginas(janela, aplicativo):
    for chave in PAGINAS:
        janela.trocar_pagina(chave)
        aplicativo.processEvents()
        assert janela.pilha.currentWidget() is janela.paginas[chave]


def test_visoes_da_agenda(janela, aplicativo):
    pagina = janela.paginas["agenda"]
    for visao in ("Dia", "Semana", "Mês"):
        pagina.segmentado.definir(visao)
        pagina._mudar_visao(visao)
        aplicativo.processEvents()
    pagina._navegar(-1)
    pagina._navegar(1)
    pagina._ir_para_hoje()
    aplicativo.processEvents()
    assert pagina.lb_periodo.text()


def test_painel_de_detalhes_da_agenda(janela, aplicativo):
    pagina = janela.paginas["agenda"]
    pagina.atualizar()
    agendamentos = pagina.repo.listar_periodo(*pagina._periodo)
    assert agendamentos, "a carga de exemplo deveria criar agendamentos"
    pagina._selecionar(int(agendamentos[0].id))
    aplicativo.processEvents()
    assert pagina.painel.isVisibleTo(pagina)
    pagina._fechar_painel()
    aplicativo.processEvents()


def test_alterar_status_pela_agenda(janela, aplicativo):
    pagina = janela.paginas["agenda"]
    agendamento = pagina.repo.listar_periodo(*pagina._periodo)[0]
    pagina._mudar_status(int(agendamento.id), "confirmado")
    aplicativo.processEvents()
    assert pagina.repo.obter(int(agendamento.id)).status == "confirmado"


def test_dialogos_abrem(janela, aplicativo):
    dialetos = [
        DialogoAgendamento(janela),
        DialogoCliente(janela),
        DialogoServico(janela),
        DialogoProfissional(janela),
        DialogoPagamento(janela),
        DialogoDespesa(janela),
        DialogoBloqueio(janela),
        DialogoProduto(janela),
        DialogoMovimentoEstoque(janela),
        DialogoVenda(janela),
    ]
    for dialogo in dialetos:
        dialogo.show()
        aplicativo.processEvents()
        assert dialogo.isVisible()
        dialogo.reject()
        aplicativo.processEvents()


def test_pdv_monta_carrinho_e_finaliza(janela, aplicativo):
    """Fluxo do PDV: adicionar produto com estoque, conferir total e registrar.

    Usa um produto COM estoque de propósito: vender item em falta abriria o
    diálogo modal de autorização e travaria o teste.
    """
    from app.db.repositories import EstoqueRepo, ProdutoRepo, VendaRepo

    produtos = [p for p in ProdutoRepo(janela.bd).listar() if p.estoque >= 3]
    assert produtos, "a carga de exemplo deveria ter produto com estoque"
    produto = produtos[0]

    dialogo = DialogoVenda(janela)
    aplicativo.processEvents()
    dialogo.campo_codigo.setText(produto.sku or produto.nome)
    dialogo._adicionar_por_codigo()
    aplicativo.processEvents()
    assert len(dialogo.itens) == 1, "o código deveria encontrar o produto"
    esperado = produto.preco_venda
    assert dialogo.lb_total.text() == utils.moeda(esperado)

    dialogo._ajustar_quantidade(1)
    aplicativo.processEvents()
    esperado = produto.preco_venda * 2
    assert dialogo.itens[0].quantidade == 2
    assert dialogo.lb_total.text() == utils.moeda(esperado)

    dialogo.campo_desconto.setValue(5.0)
    aplicativo.processEvents()
    assert dialogo.lb_total.text() == utils.moeda(esperado - 5.0)

    dialogo.accept()
    assert dialogo.salvo and dialogo.venda_id
    venda = VendaRepo(janela.bd).obter(dialogo.venda_id)
    assert venda.total == esperado - 5.0
    assert ProdutoRepo(janela.bd).obter(produto.id).estoque == produto.estoque - 2
    assert EstoqueRepo(janela.bd).historico(produto.id)


def test_pdv_edicao_de_quantidade_e_preco_na_linha(janela, aplicativo):
    """Alterar a célula do carrinho recalcula o subtotal e o total."""
    from app.db.repositories import ProdutoRepo

    produto = [p for p in ProdutoRepo(janela.bd).listar() if p.estoque >= 5][0]
    dialogo = DialogoVenda(janela)
    aplicativo.processEvents()
    dialogo._adicionar_produto(int(produto.id), 1)
    aplicativo.processEvents()

    celula_qtd = dialogo.tabela.item(0, 1)
    celula_qtd.setText("3")
    aplicativo.processEvents()
    assert dialogo.itens[0].quantidade == 3
    assert "R$" in dialogo.lb_total.text()

    celula_preco = dialogo.tabela.item(0, 2)
    celula_preco.setText("10,50")
    aplicativo.processEvents()
    assert dialogo.itens[0].preco_unitario == 10.5
    assert dialogo.itens[0].subtotal == 31.5
    dialogo.reject()


def test_pdv_bloqueia_quando_a_politica_e_bloquear(janela, aplicativo):
    """Com política 'bloquear', a validação recusa a venda sem abrir diálogo."""
    from app.db.repositories import ProdutoRepo
    from app.domain.models import VendaItem
    from app.services import pdv as regras_pdv

    sem_estoque = [p for p in ProdutoRepo(janela.bd).listar() if p.estoque <= 0]
    if not sem_estoque:
        pytest.skip("a carga de exemplo não tem produto zerado")
    produto = sem_estoque[0]
    regras_pdv.salvar_configuracao(janela.bd, politica_estoque=regras_pdv.POLITICA_BLOQUEAR)
    try:
        itens = [VendaItem(produto_id=produto.id, descricao=produto.nome,
                           quantidade=1, preco_unitario=10.0)]
        resultado = regras_pdv.validar(janela.bd, itens, 0.0)
        assert resultado.ok is False
        assert resultado.exige_autorizacao is False
        assert "Estoque insuficiente" in resultado.titulo
    finally:
        regras_pdv.salvar_configuracao(janela.bd, politica_estoque=regras_pdv.POLITICA_AUTORIZAR)


def test_dialogo_de_vendas_lista_e_mostra_itens(janela, aplicativo):
    dialogo = DialogoVendasDoDia(janela)
    dialogo.show()
    aplicativo.processEvents()
    assert dialogo.isVisible()
    assert dialogo.tabela.rowCount() > 0
    dialogo.tabela.selectRow(0)
    aplicativo.processEvents()
    assert dialogo.tabela_itens.rowCount() > 0
    dialogo.reject()


def test_pdv_suspende_e_retoma_pelo_dialogo(janela, aplicativo):
    """Carrinho guardado aparece no diálogo e volta para o carrinho do PDV."""
    from app.db.repositories import CarrinhoRepo, ProdutoRepo
    from app.domain.models import VendaItem
    from app.ui.dialogs import DialogoCarrinhosSuspensos

    produto = [p for p in ProdutoRepo(janela.bd).listar() if p.estoque >= 2][0]
    carrinho_id = CarrinhoRepo(janela.bd).salvar(
        [VendaItem(produto_id=produto.id, descricao=produto.nome, quantidade=2,
                   preco_unitario=produto.preco_venda)],
        descricao="Cliente foi buscar dinheiro")

    dialogo = DialogoCarrinhosSuspensos(janela)
    dialogo.show()
    aplicativo.processEvents()
    assert dialogo.tabela.rowCount() == 1
    dialogo.tabela.selectRow(0)
    aplicativo.processEvents()
    dialogo._retomar()
    assert dialogo.carrinho is not None
    assert dialogo.carrinho["id"] == carrinho_id

    # o carrinho do PDV recebe os itens e o botão de retomar aparece preenchido
    venda = DialogoVenda(janela)
    aplicativo.processEvents()
    venda.carrinho.definir_itens(dialogo.carrinho["itens_venda"])
    venda.carrinho.atualizar_suspensas()
    aplicativo.processEvents()
    assert len(venda.itens) == 1
    assert venda.itens[0].quantidade == 2
    venda.reject()
    CarrinhoRepo(janela.bd).remover(carrinho_id)


def test_pdv_adiciona_kit_pelo_carrinho(janela, aplicativo):
    """Kit entra no carrinho com o preço do combo, não a soma dos componentes."""
    from app.db.repositories import KitRepo

    kits = KitRepo(janela.bd).listar()
    if not kits:
        pytest.skip("a carga de exemplo não tem kits")
    kit = kits[0]
    dialogo = DialogoVenda(janela)
    aplicativo.processEvents()
    dialogo.carrinho.adicionar_kit(int(kit.id), 2)
    aplicativo.processEvents()
    assert len(dialogo.itens) == 1
    assert dialogo.itens[0].eh_kit
    assert dialogo.itens[0].preco_unitario == kit.preco
    assert dialogo.lb_total.text() == utils.moeda(kit.preco * 2)
    dialogo.reject()


def test_movimentacao_de_estoque_pela_janela(janela, aplicativo):
    from app.db.repositories import EstoqueRepo, ProdutoRepo

    produto = ProdutoRepo(janela.bd).listar()[0]
    saldo_antes = produto.estoque
    dialogo = DialogoMovimentoEstoque(janela, produto.id)
    dialogo.combo_tipo.setCurrentIndex(dialogo.combo_tipo.findData("entrada"))
    dialogo.campo_quantidade.setValue(7)
    dialogo.accept()
    assert dialogo.salvo
    assert ProdutoRepo(janela.bd).obter(produto.id).estoque == saldo_antes + 7
    assert EstoqueRepo(janela.bd).historico(produto.id)


def test_pagina_de_produtos_lista_e_filtra(janela, aplicativo):
    pagina = janela.paginas["produtos"]
    pagina.atualizar()
    aplicativo.processEvents()
    assert pagina.tabela.rowCount() > 0
    pagina.chip_repor.setChecked(True)
    pagina._alternar_filtro()
    aplicativo.processEvents()
    assert pagina.tabela.rowCount() > 0
    # com o filtro ativo, todas as linhas precisam estar em situação de reposição
    for linha in range(pagina.tabela.rowCount()):
        etiqueta = pagina.tabela.cellWidget(linha, 6)
        assert etiqueta is not None
        assert "Repor" in etiqueta.text() or "Sem estoque" in etiqueta.text()
    pagina.chip_repor.setChecked(False)
    pagina._alternar_filtro()


def test_rotinas_de_backup_pela_janela(janela, aplicativo):
    """A janela dispara o backup do dia e atualiza a barra lateral."""
    from app.db.repositories import ConfigRepo
    from app.services import rotinas

    ConfigRepo(janela.bd).definir(rotinas.CHAVE_BACKUP_ULTIMO, "")
    janela.agendador.executar()
    aplicativo.processEvents()
    assert rotinas.ultimo_backup(janela.bd)["data"] == date.today().isoformat()


def test_dialogo_agendamento_valida_conflito(janela, aplicativo):
    pagina = janela.paginas["agenda"]
    existente = pagina.repo.listar_periodo(*pagina._periodo)[0]
    dialogo = DialogoAgendamento(janela, agendamento_id=int(existente.id))
    aplicativo.processEvents()
    assert dialogo.campo_data.date().toPython() == existente.inicio_dt.date()
    assert dialogo.seletor is not None
    dialogo.reject()


def test_dialogo_agendamento_nao_confunde_data_com_horario(janela, aplicativo):
    """Regressão: os sinais de data/duração passavam QDate e int como "horário
    preferido", e o resumo tentava formatar isso como hora."""
    from datetime import datetime as _datetime

    from PySide6.QtCore import QDate

    pagina = janela.paginas["agenda"]
    existente = pagina.repo.listar_periodo(*pagina._periodo)[0]
    dialogo = DialogoAgendamento(janela, agendamento_id=int(existente.id))
    aplicativo.processEvents()

    escolhido = dialogo.seletor.selecionado()
    assert escolhido is None or isinstance(escolhido, _datetime), \
        f"horário escolhido deveria ser datetime, veio {type(escolhido).__name__}"
    assert ":" in dialogo.linhas["quando"].text()

    # mudar a data por código dispara dateChanged: nada de QDate virando horário
    dialogo.campo_data.setDate(QDate.currentDate().addDays(1))
    aplicativo.processEvents()
    escolhido = dialogo.seletor.selecionado()
    assert escolhido is None or isinstance(escolhido, _datetime)
    assert ":" in dialogo.linhas["quando"].text()

    # idem para a duração (valueChanged manda int)
    dialogo.campo_duracao.setValue(45)
    aplicativo.processEvents()
    escolhido = dialogo.seletor.selecionado()
    assert escolhido is None or isinstance(escolhido, _datetime)
    dialogo.reject()


def test_sugestao_de_encaixe(janela, aplicativo):
    dialogo = DialogoAgendamento(janela)
    aplicativo.processEvents()
    dialogo._usar_sugestao()
    aplicativo.processEvents()
    dialogo.reject()


def test_dialogo_login_modo_local(janela, aplicativo, tmp_path):
    bd = Banco(tmp_path / "login.db")
    migrations.inicializar(bd)
    dialogo = DialogoLogin(bd)
    assert dialogo.primeiro_acesso is True
    dialogo.campo_nome.setText("Marina Ribeiro")
    dialogo.campo_email.setText("marina@estudio.com")
    dialogo.campo_senha.setText("segredo123")
    dialogo.campo_senha2.setText("segredo123")
    dialogo.show()
    aplicativo.processEvents()
    dialogo._criar_conta()
    assert dialogo.usuario and dialogo.usuario["nome"] == "Marina Ribeiro"
    bd.fechar()


def test_componentes_de_grafico(janela, aplicativo):
    from app.ui.charts import (
        BarraProgresso, GraficoArea, GraficoBarras, GraficoBarrasDuplas,
        GraficoBarrasHorizontais, GraficoRosca, Legenda,
    )

    componentes = [
        GraficoBarras(), GraficoBarrasDuplas(), GraficoBarrasHorizontais(),
        GraficoRosca(), GraficoArea(), BarraProgresso("Meta", 5, 10, "#2563EB", "5 de 10"),
        Legenda([("A", "#2563EB"), ("B", "#0F9D58")]),
    ]
    componentes[0].definir([("Seg", 10), ("Ter", 20)])
    componentes[1].definir([("Out", 100.0, 50.0)])
    componentes[2].definir([("Corte", 12)])
    componentes[3].definir([("Pix", 60, "#2563EB"), ("Cartão", 40, "#6D4AFF")], "R$ 1 mil", "mês")
    componentes[4].definir(["01/10", "02/10"], [("Atendimentos", [1.0, 3.0], "#2563EB", "esq"),
                                                ("Receita", [100.0, 300.0], "#0F9D58", "dir")])
    for componente in componentes:
        componente.resize(300, 200)
        componente.grab()
    aplicativo.processEvents()
