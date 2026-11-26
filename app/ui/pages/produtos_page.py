# -*- coding: utf-8 -*-
"""Produtos e PDV: estoque, alertas de reposição e vendas."""
from __future__ import annotations

from datetime import date, timedelta
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QMessageBox, QVBoxLayout, QWidget

from app import utils
from app.db.repositories import EstoqueRepo, ProdutoRepo, VendaRepo
from app.services import lotes as servico_lotes
from app.services import pdv as regras_pdv
from app.ui import theme
from app.ui.charts import GraficoBarrasHorizontais
from app.ui.dialogs import DialogoMovimentoEstoque, DialogoLotes, DialogoProduto
from app.ui.pdv import DialogoVenda, DialogoVendasDoDia
from app.ui.pagina import Pagina
from app.ui.widgets import (
    Card, CabecalhoCard, Chip, Divisor, KpiCard, botao, botao_primario,
    campo_busca, item, limpar_layout, rotulo, tabela,
)


class PaginaProdutos(Pagina):
    titulo = "Produtos e PDV"
    subtitulo = ""
    acao_principal = "Novo produto"
    icone_acao = "box"

    def __init__(self, janela, pai: QWidget | None = None):
        super().__init__(janela, pai)
        self.produtos = ProdutoRepo(self.bd)
        self.vendas = VendaRepo(self.bd)
        self.estoque = EstoqueRepo(self.bd)
        self.apenas_repor = False
        self.apenas_validade = False

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(24, 20, 24, 20)
        raiz.setSpacing(14)

        # ---------------------------------------------------------- barra de ações
        barra = QHBoxLayout()
        barra.setSpacing(8)
        self.busca = campo_busca("Buscar produto, categoria ou código...", 320)
        self.busca.textChanged.connect(lambda _: self.atualizar())
        barra.addWidget(self.busca)

        self.chip_repor = botao("Repor", "alert")
        self.chip_repor.setCheckable(True)
        self.chip_repor.setToolTip("Mostrar somente produtos no mínimo ou abaixo do estoque")
        self.chip_repor.clicked.connect(self._alternar_filtro)
        barra.addWidget(self.chip_repor)

        self.chip_validade = botao("Validade", "calendar")
        self.chip_validade.setCheckable(True)
        self.chip_validade.setToolTip(
            "Mostrar produtos com lote vencido ou vencendo dentro do prazo de alerta")
        self.chip_validade.clicked.connect(self._alternar_filtro)
        barra.addWidget(self.chip_validade)
        barra.addStretch(1)

        self.btn_lotes = botao("", "box")
        self.btn_lotes.setFixedWidth(42)
        self.btn_lotes.setToolTip("Lotes e validade: ver, ajustar e dar baixa nos vencidos")
        self.btn_lotes.clicked.connect(self._abrir_lotes)
        barra.addWidget(self.btn_lotes)

        self.btn_kits = botao("Kits", "tag")
        self.btn_kits.setToolTip("Kits e combos: conjuntos com preço próprio")
        self.btn_kits.clicked.connect(self._abrir_kits)
        barra.addWidget(self.btn_kits)

        self.btn_movimentar = botao("", "upload")
        self.btn_movimentar.setFixedWidth(42)
        self.btn_movimentar.setToolTip("Movimentar estoque (entrada, saída ou ajuste)")
        self.btn_movimentar.clicked.connect(self._movimentar)
        barra.addWidget(self.btn_movimentar)

        self.btn_vendas = botao("Vendas do dia", "list")
        self.btn_vendas.setToolTip("Conferir, editar, cancelar ou imprimir as vendas do período")
        self.btn_vendas.clicked.connect(self._abrir_vendas)
        barra.addWidget(self.btn_vendas)

        self.btn_editar = botao("", "edit")
        self.btn_editar.setFixedWidth(42)
        self.btn_editar.setToolTip("Editar o produto selecionado")
        self.btn_editar.clicked.connect(self._editar)
        barra.addWidget(self.btn_editar)

        self.btn_pdv = botao_primario("Nova venda (PDV)", "cart")
        self.btn_pdv.clicked.connect(self._nova_venda)
        barra.addWidget(self.btn_pdv)
        raiz.addLayout(barra)

        # ---------------------------------------------------------- indicadores
        self.linha_kpis = QHBoxLayout()
        self.linha_kpis.setSpacing(16)
        self.kpi_itens = KpiCard("Produtos ativos", "0", "box", "", "primary")
        self.kpi_custo = KpiCard("Estoque a preço de custo", "R$ 0,00", "money", "", "purple")
        self.kpi_venda = KpiCard("Estoque a preço de venda", "R$ 0,00", "chart", "", "green")
        self.kpi_repor = KpiCard("Precisam de reposição", "0", "alert", "", "amber")
        self.kpi_validade = KpiCard("Vencendo ou vencidos", "0", "calendar", "", "red")
        for kpi in (self.kpi_itens, self.kpi_custo, self.kpi_venda, self.kpi_repor,
                    self.kpi_validade):
            self.linha_kpis.addWidget(kpi, 1)
        raiz.addLayout(self.linha_kpis)

        # ---------------------------------------------------------- corpo
        corpo = QHBoxLayout()
        corpo.setSpacing(16)

        cartao = Card()
        cabecalho = CabecalhoCard("Estoque", "Duplo clique para editar o produto")
        self.lb_resumo = QLabel("")
        self.lb_resumo.setObjectName("SubTitulo")
        cabecalho.adicionar(self.lb_resumo)
        cartao.corpo().addWidget(cabecalho)
        self.tabela = tabela(
            ["PRODUTO", "ESTOQUE", "CUSTO", "VENDA", "MARGEM", "VALIDADE", "SITUAÇÃO"],
            [142, 66, 68, 72, 68, 110, 108])
        self.tabela.itemDoubleClicked.connect(lambda _: self._editar())
        cartao.corpo().addWidget(self.tabela, 1)
        corpo.addWidget(cartao, 3)

        direita = QVBoxLayout()
        direita.setSpacing(16)

        self.cartao_vendas = Card()
        cabecalho_vendas = QHBoxLayout()
        coluna_vendas = QVBoxLayout()
        coluna_vendas.setSpacing(2)
        coluna_vendas.addWidget(rotulo("Vendas de hoje", "TituloCard"))
        self.lb_vendas_resumo = rotulo("Nenhuma venda registrada", "SubTitulo")
        coluna_vendas.addWidget(self.lb_vendas_resumo)
        cabecalho_vendas.addLayout(coluna_vendas)
        cabecalho_vendas.addStretch(1)
        self.cartao_vendas.corpo().addLayout(cabecalho_vendas)
        self.cartao_vendas.corpo().addWidget(Divisor())
        self.layout_vendas = QVBoxLayout()
        self.layout_vendas.setSpacing(8)
        self.cartao_vendas.corpo().addLayout(self.layout_vendas)
        self.cartao_vendas.corpo().addStretch(1)
        direita.addWidget(self.cartao_vendas)

        cartao_top = Card()
        cartao_top.corpo().addWidget(
            CabecalhoCard("Mais vendidos", "Quantidade nos últimos 30 dias"))
        self.grafico = GraficoBarrasHorizontais(altura=170)
        cartao_top.corpo().addWidget(self.grafico)
        direita.addWidget(cartao_top, 1)
        corpo.addLayout(direita, 2)
        raiz.addLayout(corpo, 1)

    # ------------------------------------------------------------- dados
    def atualizar(self) -> None:
        config_pdv = regras_pdv.configuracao(self.bd)
        resumo_validade = servico_lotes.resumo_validade(self.bd, config_pdv.validade_dias)
        produtos_com_alerta = {lote.produto_id for lote in resumo_validade["lotes"]}

        produtos = self.produtos.listar(self.busca.text().strip(), True, self.apenas_repor)
        if self.apenas_validade:
            produtos = [p for p in produtos if p.id in produtos_com_alerta]
        self.chip_repor.setChecked(self.apenas_repor)
        self.chip_validade.setChecked(self.apenas_validade)
        self._estilo_filtro()

        valor = self.produtos.valor_estoque()
        para_repor = self.produtos.estoque_baixo()
        self.kpi_itens.atualizar(str(valor["itens"]), "no catálogo", "flat")
        self.kpi_custo.atualizar(utils.moeda(valor["custo"]), "capital parado", "flat")
        self.kpi_venda.atualizar(utils.moeda(valor["venda"]), "potencial de venda", "flat")
        self.kpi_repor.atualizar(str(len(para_repor)), "no mínimo ou abaixo", "flat")
        self.kpi_validade.atualizar(
            str(resumo_validade["vencidos"] + resumo_validade["vencendo"]),
            f"{resumo_validade['vencidos']} vencido(s) · alerta em "
            f"{config_pdv.validade_dias} dias", "flat")

        self.subtitulo = (f"{len(produtos)} produto(s) · "
                          f"{len(para_repor)} para repor · "
                          f"{resumo_validade['vencidos']} vencido(s) · estoque avaliado em "
                          f"{utils.moeda(valor['custo'])} a preço de custo")
        self.janela.superior.definir(self.titulo, self.subtitulo, self.acao_principal, self.icone_acao)
        self.lb_resumo.setText(f"{len(produtos)} produto(s) listado(s)")

        self.tabela.setRowCount(0)
        for produto in produtos:
            linha = self.tabela.rowCount()
            self.tabela.insertRow(linha)
            nome = item(produto.nome, True)
            nome.setData(Qt.UserRole, produto.id)
            self.tabela.setItem(linha, 0, nome)
            self.tabela.setItem(linha, 1, item(f"{produto.estoque:g} {produto.unidade}", True))
            self.tabela.setItem(linha, 2, item(utils.moeda(produto.preco_custo)))
            self.tabela.setItem(linha, 3, item(utils.moeda(produto.preco_venda), True))
            self.tabela.setItem(linha, 4, item(f"{produto.margem_pct:.0f}%",
                                               cor=theme.cor("green") if produto.margem >= 0 else theme.cor("red")))
            self.tabela.setItem(linha, 5, self._celula_validade(produto,
                                                                config_pdv.validade_dias))
            cor, fundo, rotulo_situacao = self._situacao(produto)
            self.tabela.setCellWidget(linha, 6, Chip(rotulo_situacao, cor, fundo, True))
            celula = self.tabela.item(linha, 1)
            if celula is not None:
                celula.setToolTip(f"Estoque mínimo configurado: {produto.estoque_minimo:g} "
                                  f"{produto.unidade}")

        self._montar_vendas(para_repor)
        self._montar_grafico()

    def _celula_validade(self, produto, alerta_dias: int):
        """Mostra a próxima validade (ou o alerta de vencido) na coluna da tabela."""
        if not produto.controla_lote:
            celula = item("—", cor=theme.cor("muted"))
            celula.setToolTip("Produto sem controle de validade")
            return celula
        if produto.estoque_vencido and produto.estoque_vencido > 0:
            celula = item(f"{produto.estoque_vencido:g} vencida(s)", True, cor=theme.cor("red"))
            celula.setToolTip("Há lote vencido com saldo: dê baixa em Lotes e validade")
            return celula
        if produto.proxima_validade:
            proxima = utils.data_br(produto.proxima_validade)
            proxima_data = utils._como_data(produto.proxima_validade)
            dias = (proxima_data.date() - date.today()).days if proxima_data else None
            cor = theme.cor("amber") if dias is not None and dias <= alerta_dias else theme.cor("sub")
            celula = item(proxima, cor=cor)
            celula.setToolTip(f"Vence em {dias} dia(s)" if dias is not None else "")
            return celula
        return item("sem lote", cor=theme.cor("muted"))

    @staticmethod
    def _situacao(produto):
        if produto.estoque <= 0:
            return theme.cor("red"), theme.cor("red_l"), "Sem estoque"
        if produto.estoque <= produto.estoque_minimo:
            return theme.cor("amber"), theme.cor("amber_l"), "Repor"
        return theme.cor("green"), theme.cor("green_l"), "Disponível"

    def _estilo_filtro(self) -> None:
        if self.apenas_repor:
            self.chip_repor.setStyleSheet(
                f"QPushButton {{ background: {theme.cor('amber_l')}; color: {theme.cor('amber')};"
                f" border: 1px solid {theme.cor('amber_l')}; border-radius: 18px;"
                f" padding: 0 14px; font-weight: 700; }}")
        else:
            self.chip_repor.setStyleSheet(
                f"QPushButton {{ background: {theme.cor('card')}; color: {theme.cor('sub')};"
                f" border: 1px solid {theme.cor('border')}; border-radius: 18px;"
                f" padding: 0 14px; font-weight: 500; }}")

    def _montar_vendas(self, para_repor: list) -> None:
        limpar_layout(self.layout_vendas)
        hoje = date.today()
        resumo = self.vendas.resumo(hoje, hoje)
        self.lb_vendas_resumo.setText(
            f"{resumo['quantidade']} venda(s) · {utils.moeda(resumo['total'])}")
        vendas = self.vendas.listar(hoje, hoje, limite=6)
        if not vendas:
            aviso = QLabel("Nenhuma venda registrada hoje.")
            aviso.setObjectName("SubTitulo")
            self.layout_vendas.addWidget(aviso)
        for venda in vendas:
            linha = QHBoxLayout()
            dados = QVBoxLayout()
            dados.setSpacing(0)
            titulo = QLabel(venda.cliente_nome or "Consumidor final")
            titulo.setStyleSheet("font-weight: 600;")
            detalhe = QLabel(f"Venda #{venda.id} · {venda.forma_pagamento}")
            detalhe.setObjectName("SubTitulo")
            dados.addWidget(titulo)
            dados.addWidget(detalhe)
            linha.addLayout(dados, 1)
            valor = QLabel(utils.moeda(venda.total))
            valor.setStyleSheet("font-weight: 700;")
            linha.addWidget(valor)
            if venda.status != "recebido":
                linha.addWidget(Chip("A receber", theme.cor("amber"), theme.cor("amber_l")))
            self.layout_vendas.addLayout(linha)

        if para_repor:
            self.layout_vendas.addWidget(Divisor())
            alerta = QLabel("Reposição sugerida: " + ", ".join(
                f"{p.nome} ({p.estoque:g})" for p in para_repor[:3]))
            alerta.setWordWrap(True)
            alerta.setStyleSheet(f"color: {theme.cor('amber')}; font-size: 11.5px;")
            self.layout_vendas.addWidget(alerta)

    def _montar_grafico(self) -> None:
        inicio = date.today() - timedelta(days=29)
        ranking = self.produtos.mais_vendidos(inicio, date.today(), limite=5)
        self.grafico.definir([(linha["nome"], float(linha["quantidade"])) for linha in ranking],
                             theme.cor("primary"), lambda v: f"{v:.0f} un",
                             largura_rotulo=190)

    # ------------------------------------------------------------- ações
    def _alternar_filtro(self) -> None:
        self.apenas_repor = self.chip_repor.isChecked()
        self.apenas_validade = self.chip_validade.isChecked()
        self.atualizar()

    def _abrir_lotes(self) -> None:
        identificador = self._produto_selecionado()
        if not identificador:
            QMessageBox.information(
                self, "Selecione um produto",
                "Escolha o produto na lista para ver os lotes e as validades.")
            return
        try:
            dialogo = DialogoLotes(self.janela, int(identificador))
        except ValueError as erro:
            QMessageBox.warning(self, "Lotes indisponíveis", str(erro))
            return
        dialogo.exec()
        self.janela.atualizar_tudo()

    def _abrir_kits(self) -> None:
        from app.ui.kits_ui import DialogoKits

        DialogoKits(self.janela).exec()
        self.janela.atualizar_tudo()

    def _produto_selecionado(self) -> int | None:
        linha = self.tabela.currentRow()
        if linha < 0:
            return None
        celula = self.tabela.item(linha, 0)
        return celula.data(Qt.UserRole) if celula else None

    def _movimentar(self) -> None:
        dialogo = DialogoMovimentoEstoque(self.janela, self._produto_selecionado())
        if dialogo.exec() == QDialog.Accepted:
            self.janela.atualizar_tudo()

    def _editar(self) -> None:
        identificador = self._produto_selecionado()
        if not identificador:
            QMessageBox.information(self, "Selecione um produto",
                                    "Escolha um produto na lista para editar.")
            return
        dialogo = DialogoProduto(self.janela, int(identificador))
        if dialogo.exec() == QDialog.Accepted:
            self.janela.atualizar_tudo()

    def _nova_venda(self) -> None:
        if not self.produtos.listar():
            QMessageBox.information(
                self, "Nenhum produto cadastrado",
                "Cadastre produtos antes de registrar uma venda.")
            return
        dialogo = DialogoVenda(self.janela)
        if dialogo.exec() == QDialog.Accepted:
            self.janela.atualizar_tudo()

    def _abrir_vendas(self) -> None:
        dialogo = DialogoVendasDoDia(self.janela)
        dialogo.exec()
        self.janela.atualizar_tudo()

    def executar_acao_principal(self) -> None:
        dialogo = DialogoProduto(self.janela)
        if dialogo.exec() == QDialog.Accepted:
            self.janela.atualizar_tudo()
