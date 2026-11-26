# -*- coding: utf-8 -*-
"""Telas de kits e combos: lista e formulário de composição."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QHBoxLayout,
    QHeaderView, QLabel, QLineEdit, QMessageBox, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from app import utils
from app.db.repositories import KitRepo, ProdutoRepo
from app.domain.models import Kit, KitItem
from app.services import kits as servico_kits
from app.ui import theme
from app.ui.dialogs import DialogoBase
from app.ui.widgets import (
    Card, CabecalhoCard, Chip, Divisor, botao, botao_primario, item, rotulo, tabela,
)


class DialogoKits(DialogoBase):
    """Lista de kits com atalhos para criar, editar e desativar."""

    def __init__(self, janela):
        super().__init__(janela, "Kits e combos", 900, 620)
        self.bd = janela.bd
        self.repo = KitRepo(self.bd)

        cartao = Card()
        cabecalho = CabecalhoCard(
            "Kits e combos", "Conjuntos vendidos com preço próprio; o estoque baixa dos componentes")
        self.lb_total = QLabel("")
        self.lb_total.setObjectName("SubTitulo")
        cabecalho.adicionar(self.lb_total)
        cartao.corpo().addWidget(cabecalho)

        self.tabela = tabela(
            ["KIT", "COMPONENTES", "CUSTO", "PREÇO", "MARGEM", "ECONOMIA", "MONTA"],
            [200, 100, 90, 90, 80, 95, 80])
        self.tabela.itemDoubleClicked.connect(lambda _: self._editar())
        cartao.corpo().addWidget(self.tabela, 1)

        self.lb_detalhe = QLabel("")
        self.lb_detalhe.setWordWrap(True)
        self.lb_detalhe.setObjectName("SubTitulo")
        self.tabela.itemSelectionChanged.connect(self._mostrar_detalhe)
        cartao.corpo().addWidget(self.lb_detalhe)
        self.raiz.addWidget(cartao, 1)

        rodape = QHBoxLayout()
        novo = botao_primario("Novo kit", "plus")
        novo.clicked.connect(self._novo)
        editar = botao("Editar kit", "edit")
        editar.clicked.connect(self._editar)
        desativar = botao("Desativar kit", "trash", "Perigo")
        desativar.clicked.connect(self._desativar)
        rodape.addWidget(novo)
        rodape.addWidget(editar)
        rodape.addWidget(desativar)
        rodape.addStretch(1)
        fechar = botao("Fechar")
        fechar.clicked.connect(self.reject)
        rodape.addWidget(fechar)
        self.raiz.addLayout(rodape)

        self._kits: list[Kit] = []
        self._recarregar()

    def _recarregar(self) -> None:
        self._kits = self.repo.listar(False)
        self.lb_total.setText(f"{len([k for k in self._kits if k.ativo])} kit(s) ativo(s)")
        self.tabela.setRowCount(0)
        for kit in self._kits:
            linha = self.tabela.rowCount()
            self.tabela.insertRow(linha)
            nome = item(kit.nome, True)
            nome.setData(Qt.UserRole, kit.id)
            if not kit.ativo:
                nome.setForeground(Qt.gray)
            self.tabela.setItem(linha, 0, nome)
            self.tabela.setItem(linha, 1, item(str(kit.componentes),
                                               alinhamento=Qt.AlignRight | Qt.AlignVCenter))
            self.tabela.setItem(linha, 2, item(utils.moeda(kit.custo),
                                               alinhamento=Qt.AlignRight | Qt.AlignVCenter))
            self.tabela.setItem(linha, 3, item(utils.moeda(kit.preco), True,
                                               alinhamento=Qt.AlignRight | Qt.AlignVCenter))
            self.tabela.setItem(linha, 4, item(f"{kit.margem_pct:.0f}%",
                                               cor=(theme.cor("green") if kit.margem >= 0
                                                    else theme.cor("red")),
                                               alinhamento=Qt.AlignRight | Qt.AlignVCenter))
            self.tabela.setItem(linha, 5, item(
                utils.moeda(kit.economia) if kit.economia else "—",
                alinhamento=Qt.AlignRight | Qt.AlignVCenter))
            celula = item(f"{kit.quantos_disponiveis}", True)
            celula.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            if kit.quantos_disponiveis <= 0:
                celula.setForeground(Qt.red)
            self.tabela.setItem(linha, 6, celula)
        if self._kits:
            self.tabela.selectRow(0)
        else:
            self._mostrar_detalhe()

    def _kit_selecionado(self) -> Kit | None:
        linha = self.tabela.currentRow()
        if 0 <= linha < len(self._kits):
            return self._kits[linha]
        return None

    def _mostrar_detalhe(self) -> None:
        kit = self._kit_selecionado()
        if kit is None:
            self.lb_detalhe.setText("Nenhum kit selecionado.")
            return
        if not kit.itens:
            self.lb_detalhe.setText("Este kit não tem componentes cadastrados — não é vendável.")
            return
        composicao = ", ".join(f"{i.produto_nome} x{i.quantidade:g}" for i in kit.itens)
        self.lb_detalhe.setText(
            f"{kit.nome}: {composicao}. Vendido avulso sairia por "
            f"{utils.moeda(kit.preco_avulso)} — no kit, {utils.moeda(kit.preco)}.")

    def _novo(self) -> None:
        dialogo = DialogoKit(self.janela)
        if dialogo.exec() == QDialog.Accepted:
            self.salvo = True
            self._recarregar()

    def _editar(self) -> None:
        kit = self._kit_selecionado()
        if kit is None:
            QMessageBox.information(self, "Selecione um kit", "Escolha o kit na lista.")
            return
        dialogo = DialogoKit(self.janela, int(kit.id))
        if dialogo.exec() == QDialog.Accepted:
            self.salvo = True
            self._recarregar()

    def _desativar(self) -> None:
        kit = self._kit_selecionado()
        if kit is None or not kit.ativo:
            QMessageBox.information(self, "Selecione um kit ativo",
                                    "O kit já está desativado ou não foi escolhido.")
            return
        if QMessageBox.question(
                self, "Desativar kit",
                f"Desativar o kit {kit.nome}? As vendas já feitas são preservadas."
        ) != QMessageBox.Yes:
            return
        self.repo.excluir(int(kit.id))
        self.salvo = True
        self._recarregar()


class DialogoKit(DialogoBase):
    """Formulário do kit: dados, preço e composição."""

    def __init__(self, janela, kit_id: int | None = None):
        super().__init__(janela, "Editar kit" if kit_id else "Novo kit", 940, 660)
        self.bd = janela.bd
        self.kit_id = int(kit_id) if kit_id else None
        self.repo = KitRepo(self.bd)
        self.composicao: list[KitItem] = []
        self._produtos = {p.id: p for p in ProdutoRepo(self.bd).listar()}

        corpo = QHBoxLayout()
        corpo.setSpacing(16)
        corpo.addWidget(self._montar_dados(), 2)
        corpo.addWidget(self._montar_composicao(), 3)
        self.raiz.addLayout(corpo, 1)
        self.raiz.addLayout(self.rodape("Salvar kit", bool(kit_id)))

        if self.kit_id:
            self._carregar(self.kit_id)
        self._atualizar_tabela()

    # ------------------------------------------------------------- montagem
    def _montar_dados(self) -> Card:
        cartao = Card()
        formulario = QFormLayout()
        cartao.corpo().addLayout(formulario)
        formulario.setSpacing(12)

        self.campo_nome = QLineEdit()
        self.campo_descricao = QLineEdit()
        self.campo_preco = QDoubleSpinBox()
        self.campo_preco.setMaximum(1_000_000)
        self.campo_preco.setDecimals(2)
        self.campo_preco.setPrefix("R$ ")
        self.campo_preco.setGroupSeparatorShown(True)
        self.campo_preco.valueChanged.connect(self._atualizar_resumo)
        self.combo_cor = QComboBox()
        for nome, codigo in (("Roxo", "#6D4AFF"), ("Azul", "#2563EB"), ("Verde", "#0F9D58"),
                             ("Teal", "#0E8C99"), ("Âmbar", "#C97A00"), ("Rosa", "#C92F72")):
            self.combo_cor.addItem(nome, codigo)
        self.check_ativo = QLabel("Kits desativados não aparecem no PDV.")
        self.check_ativo.setObjectName("SubTitulo")

        for rotulo_txt, widget in (("Nome *", self.campo_nome),
                                   ("Descrição", self.campo_descricao),
                                   ("Preço do kit *", self.campo_preco),
                                   ("Cor no PDV", self.combo_cor)):
            widget.setMinimumHeight(38)
            formulario.addRow(rotulo(rotulo_txt, "Rotulo"), widget)

        self.lb_resumo = QLabel("")
        self.lb_resumo.setWordWrap(True)
        self.lb_resumo.setStyleSheet(
            f"background: #F8FAFD; border: 1px solid {theme.cor('border2')};"
            f" border-radius: 10px; padding: 10px 12px; color: {theme.cor('sub')};")
        cartao.corpo().addWidget(self.lb_resumo)
        cartao.corpo().addWidget(self.check_ativo)
        cartao.corpo().addStretch(1)
        return cartao

    def _montar_composicao(self) -> Card:
        cartao = Card()
        cartao.corpo().addWidget(rotulo("Composição do kit", "TituloCard"))
        cartao.corpo().addWidget(Divisor())

        linha_add = QHBoxLayout()
        linha_add.setSpacing(8)
        self.combo_produto = QComboBox()
        self.combo_produto.setEditable(True)
        self.combo_produto.setInsertPolicy(QComboBox.NoInsert)
        for produto in self._produtos.values():
            self.combo_produto.addItem(
                f"{produto.nome}  ·  {utils.moeda(produto.preco_venda)}", produto.id)
        self.combo_produto.setMinimumHeight(38)
        linha_add.addWidget(self.combo_produto, 1)
        self.campo_quantidade = QDoubleSpinBox()
        self.campo_quantidade.setRange(1, 999)
        self.campo_quantidade.setDecimals(0)
        self.campo_quantidade.setValue(1)
        self.campo_quantidade.setMinimumHeight(38)
        self.campo_quantidade.setFixedWidth(80)
        linha_add.addWidget(self.campo_quantidade)
        adicionar = botao("Adicionar", "plus")
        adicionar.clicked.connect(self._adicionar)
        linha_add.addWidget(adicionar)
        cartao.corpo().addLayout(linha_add)

        self.tabela = QTableWidget(0, 5)
        self.tabela.setHorizontalHeaderLabels(
            ["COMPONENTE", "QTD", "CUSTO UN.", "CUSTO TOTAL", "DISPONÍVEL"])
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.setShowGrid(False)
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabela.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tabela.setEditTriggers(QAbstractItemView.NoEditTriggers)
        # o nome do componente ocupa o espaço; as colunas numéricas se ajustam
        self.tabela.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for coluna in range(1, 5):
            self.tabela.horizontalHeader().setSectionResizeMode(
                coluna, QHeaderView.ResizeToContents)
        self.tabela.verticalHeader().setDefaultSectionSize(44)
        cartao.corpo().addWidget(self.tabela, 1)

        linha_acoes = QHBoxLayout()
        remover = botao("Remover componente", "trash", "Perigo")
        remover.clicked.connect(self._remover)
        linha_acoes.addWidget(remover)
        linha_acoes.addStretch(1)
        cartao.corpo().addLayout(linha_acoes)
        return cartao

    # ------------------------------------------------------------- dados
    def _carregar(self, kit_id: int) -> None:
        kit = self.repo.obter(kit_id)
        if kit is None:
            return
        self.campo_nome.setText(kit.nome)
        self.campo_descricao.setText(kit.descricao or "")
        self.campo_preco.setValue(float(kit.preco))
        indice = self.combo_cor.findData(kit.cor)
        if indice >= 0:
            self.combo_cor.setCurrentIndex(indice)
        self.composicao = list(kit.itens)
        if not kit.ativo:
            self.botao_salvar.setText("Reativar e salvar")

    def _adicionar(self) -> None:
        produto_id = self.combo_produto.currentData()
        if produto_id is None:
            self.aviso("Componente obrigatório", "Escolha o produto que entra no kit.")
            return
        quantidade = self.campo_quantidade.value()
        existente = next((i for i in self.composicao if i.produto_id == produto_id), None)
        produto = self._produtos[produto_id]
        if existente:
            existente.quantidade += quantidade
        else:
            self.composicao.append(KitItem(
                produto_id=int(produto_id), produto_nome=produto.nome, unidade=produto.unidade,
                preco_custo=float(produto.preco_custo), preco_venda=float(produto.preco_venda),
                quantidade=quantidade))
        self.campo_quantidade.setValue(1)
        self._atualizar_tabela()

    def _remover(self) -> None:
        linha = self.tabela.currentRow()
        if 0 <= linha < len(self.composicao):
            self.composicao.pop(linha)
            self._atualizar_tabela()

    def _atualizar_tabela(self) -> None:
        from app.services import lotes as servico_lotes

        self.tabela.setRowCount(0)
        for componente in self.composicao:
            disponivel = servico_lotes.disponivel_valido(self.bd, int(componente.produto_id))
            linha = self.tabela.rowCount()
            self.tabela.insertRow(linha)
            self.tabela.setItem(linha, 0, QTableWidgetItem(componente.produto_nome))
            self.tabela.setItem(linha, 1, QTableWidgetItem(f"{componente.quantidade:g}"))
            self.tabela.setItem(linha, 2, QTableWidgetItem(utils.moeda(componente.preco_custo)))
            self.tabela.setItem(linha, 3, QTableWidgetItem(utils.moeda(componente.custo_total)))
            celula = QTableWidgetItem(f"{disponivel:g} {componente.unidade}")
            if disponivel < componente.quantidade:
                celula.setForeground(Qt.red)
            self.tabela.setItem(linha, 4, celula)
        self._atualizar_resumo()

    def _atualizar_resumo(self) -> None:
        custo = sum(i.custo_total for i in self.composicao)
        avulso = sum(i.quantidade * i.preco_venda for i in self.composicao)
        preco = self.campo_preco.value()
        margem = preco - custo
        percentual = (margem / preco * 100) if preco else 0.0
        economia = max(0.0, avulso - preco)
        self.lb_resumo.setText(
            f"Custo dos componentes: {utils.moeda(custo)}\n"
            f"Somado avulso: {utils.moeda(avulso)}\n"
            f"Margem no kit: {utils.moeda(margem)} ({percentual:.1f}%)"
            + (f"\nCliente economiza: {utils.moeda(economia)}" if economia else
               "\nO kit não dá desconto em relação aos itens separados."))

    # ------------------------------------------------------------- gravação
    def accept(self) -> None:  # noqa: N802
        if not self.campo_nome.text().strip():
            self.aviso("Nome obrigatório", "Informe o nome do kit.")
            return
        if self.campo_preco.value() <= 0:
            self.aviso("Preço inválido", "Informe o preço de venda do kit.")
            return
        if not self.composicao:
            self.aviso("Kit vazio", "Inclua pelo menos um componente no kit.")
            return
        kit = Kit(id=self.kit_id, nome=self.campo_nome.text().strip(),
                  descricao=self.campo_descricao.text().strip(),
                  preco=self.campo_preco.value(), cor=self.combo_cor.currentData(), ativo=1,
                  itens=self.composicao)
        try:
            self.kit_id = self.repo.salvar(kit)
        except Exception as erro:  # noqa: BLE001
            self.aviso("Não foi possível salvar", str(erro))
            return
        self.salvo = True
        super().accept()
