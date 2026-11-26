# -*- coding: utf-8 -*-
"""PDV: carrinho reutilizável, venda avulsa, fechamento unificado e conferência.

O carrinho (`CarrinhoProdutos`) é usado em dois lugares: na venda de balcão e no
fechamento do atendimento — assim as melhorias de balcão valem nos dois fluxos.
"""
from __future__ import annotations

from datetime import date

from PySide6.QtCore import QDate, Qt, Signal
from PySide6.QtGui import QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDateEdit, QDialog, QDoubleSpinBox, QFrame, QGridLayout,
    QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit, QMessageBox, QPushButton,
    QScrollArea, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from app import config, utils
from app.db.repositories import ProdutoRepo, VendaRepo
from app.domain.models import Venda, VendaItem
from app.services import fechamento as servico_fechamento
from app.services import impressao
from app.services import pdv as regras_pdv
from app.ui import theme
from app.ui.dialogs import DialogoBase, combo_clientes, dinheiro
from app.ui.widgets import Card, Divisor, botao, botao_primario, rotulo

COLUNAS = ["PRODUTO", "QTD", "UNITÁRIO", "DESC.", "SUBTOTAL", "ESTOQUE"]
EDITAVEIS = (1, 2, 3)


def para_numero(texto: str) -> float | None:
    """Converte '45,90', 'R$ 45,90' ou '45.90' em float."""
    limpo = (texto or "").replace("R$", "").strip()
    if not limpo:
        return None
    if "," in limpo and "." in limpo:
        limpo = limpo.replace(".", "").replace(",", ".")
    else:
        limpo = limpo.replace(",", ".")
    try:
        return float(limpo)
    except ValueError:
        return None


# =====================================================================  autorização
class DialogoAutorizacao(DialogoBase):
    """Pedido de autorização para venda fora do padrão (desconto/estoque)."""

    def __init__(self, janela, titulo: str, mensagem: str, detalhes: list[str],
                 usuario: str = "", texto_ok: str = "Autorizar e concluir"):
        super().__init__(janela, titulo, 560, 480)
        self.bd = janela.bd
        self.motivo = ""

        cartao = Card()
        coluna = cartao.corpo()
        coluna.addWidget(rotulo(mensagem, "SubTitulo"))
        coluna.addWidget(Divisor())
        for linha in detalhes:
            etiqueta = QLabel("•  " + linha)
            etiqueta.setWordWrap(True)
            etiqueta.setStyleSheet(f"color: {theme.cor('sub')}; font-size: 12px;")
            coluna.addWidget(etiqueta)
        coluna.addWidget(Divisor())

        self.campo_usuario = QLineEdit(usuario or "responsável")
        self.campo_usuario.setMinimumHeight(38)
        self.campo_motivo = QLineEdit()
        self.campo_motivo.setPlaceholderText("Ex.: cliente antigo, promoção autorizada...")
        self.campo_motivo.setMinimumHeight(38)
        coluna.addWidget(rotulo("Quem autoriza", "Rotulo"))
        coluna.addWidget(self.campo_usuario)
        coluna.addWidget(rotulo("Motivo", "Rotulo"))
        coluna.addWidget(self.campo_motivo)
        coluna.addStretch(1)
        self.raiz.addWidget(cartao, 1)
        self.raiz.addLayout(self.rodape(texto_ok, "check"))

    def accept(self) -> None:  # noqa: N802
        if not self.campo_usuario.text().strip():
            self.aviso("Informe quem autoriza", "O nome de quem autoriza é obrigatório.")
            return
        if not self.campo_motivo.text().strip():
            self.aviso("Informe o motivo", "Descreva brevemente o motivo da autorização.")
            return
        self.motivo = self.campo_motivo.text().strip()
        self.salvo = True
        super().accept()


# =====================================================================  carrinho
class CarrinhoProdutos(Card):
    """Carrinho de produtos reutilizável (venda avulsa e fechamento)."""

    mudou = Signal()

    def __init__(self, bd, janela, titulo: str = "Produtos da venda",
                 pai: QWidget | None = None):
        super().__init__(pai)
        self.bd = bd
        self.janela = janela
        self.itens: list[VendaItem] = []
        self._sincronizando = False
        self._produtos: dict[int, object] = {}
        self._kits: dict[int, object] = {}
        self._montar(titulo)
        self._recarregar_produtos()
        self._montar_favoritos()
        self._atualizar_tabela()

    # ------------------------------------------------------------- montagem
    def _montar(self, titulo: str) -> None:
        coluna = self.corpo()
        coluna.setSpacing(10)

        topo = QHBoxLayout()
        topo.addWidget(rotulo(titulo, "TituloCard"))
        topo.addStretch(1)
        topo.addWidget(rotulo(
            "F2 código · F3 busca · Del remove · +/− quantidade", "SubTitulo"))
        coluna.addLayout(topo)
        coluna.addWidget(Divisor())

        linha_codigo = QHBoxLayout()
        linha_codigo.setSpacing(8)
        self.campo_codigo = QLineEdit()
        self.campo_codigo.setPlaceholderText(
            "Passe o leitor de código de barras ou digite o código/nome e pressione Enter")
        self.campo_codigo.setMinimumHeight(42)
        self.campo_codigo.returnPressed.connect(self.adicionar_por_codigo)
        linha_codigo.addWidget(self.campo_codigo, 1)
        botao_codigo = botao_primario("Adicionar (Enter)", "plus")
        botao_codigo.clicked.connect(self.adicionar_por_codigo)
        linha_codigo.addWidget(botao_codigo)
        coluna.addLayout(linha_codigo)

        linha_add = QHBoxLayout()
        linha_add.setSpacing(8)
        self.combo_produto = QComboBox()
        self.combo_produto.setEditable(True)
        self.combo_produto.setInsertPolicy(QComboBox.NoInsert)
        self.combo_produto.lineEdit().setPlaceholderText("Buscar produto por nome ou categoria...")
        self.combo_produto.setMinimumHeight(40)
        linha_add.addWidget(self.combo_produto, 1)

        self.campo_quantidade = QDoubleSpinBox()
        self.campo_quantidade.setRange(1, 999)
        self.campo_quantidade.setDecimals(0)
        self.campo_quantidade.setValue(1)
        self.campo_quantidade.setMinimumHeight(40)
        self.campo_quantidade.setFixedWidth(88)
        linha_add.addWidget(self.campo_quantidade)

        botao_adicionar = botao("Adicionar item")
        botao_adicionar.clicked.connect(self.adicionar)
        linha_add.addWidget(botao_adicionar)
        coluna.addLayout(linha_add)

        coluna.addWidget(rotulo("Mais vendidos — clique para adicionar", "Rotulo"))
        self.area_favoritos = QScrollArea()
        self.area_favoritos.setWidgetResizable(True)
        self.area_favoritos.setMinimumHeight(104)
        self.area_favoritos.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.area_favoritos.setStyleSheet(
            f"QScrollArea {{ border: 1px solid {theme.cor('border2')}; border-radius: 10px;"
            f" background: #FBFCFE; }}")
        self.conteudo_favoritos = QWidget()
        self.grade_favoritos = QGridLayout(self.conteudo_favoritos)
        self.grade_favoritos.setContentsMargins(8, 8, 8, 8)
        self.grade_favoritos.setSpacing(8)
        self.area_favoritos.setWidget(self.conteudo_favoritos)
        coluna.addWidget(self.area_favoritos)

        self.tabela = QTableWidget(0, len(COLUNAS))
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.setShowGrid(False)
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabela.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tabela.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tabela.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tabela.verticalHeader().setDefaultSectionSize(46)
        self.tabela.itemChanged.connect(self._celula_alterada)
        coluna.addWidget(self.tabela, 1)

        linha_acoes = QHBoxLayout()
        linha_acoes.setSpacing(6)
        self.botao_menos = botao("−", None)
        self.botao_menos.setFixedWidth(44)
        self.botao_menos.setToolTip("Diminuir a quantidade do item selecionado")
        self.botao_menos.clicked.connect(lambda: self.ajustar_quantidade(-1))
        self.botao_mais = botao("+", None)
        self.botao_mais.setFixedWidth(44)
        self.botao_mais.setToolTip("Aumentar a quantidade do item selecionado")
        self.botao_mais.clicked.connect(lambda: self.ajustar_quantidade(1))
        remover = botao("Remover item", "trash", "Perigo")
        remover.clicked.connect(self.remover)
        limpar = botao("Limpar carrinho", "x")
        limpar.clicked.connect(self.limpar)
        suspender = botao("Suspender", "clock")
        suspender.setToolTip("Guardar o carrinho para retomar depois (cliente foi buscar dinheiro)")
        suspender.clicked.connect(self.suspender)
        self.botao_retomar = botao("Retomar", "upload")
        self.botao_retomar.setToolTip("Retomar uma venda suspensa")
        self.botao_retomar.clicked.connect(self.retomar)
        linha_acoes.addWidget(self.botao_menos)
        linha_acoes.addWidget(self.botao_mais)
        linha_acoes.addWidget(remover)
        linha_acoes.addWidget(limpar)
        linha_acoes.addWidget(suspender)
        linha_acoes.addWidget(self.botao_retomar)
        linha_acoes.addStretch(1)
        linha_acoes.addWidget(rotulo("Duplo clique edita QTD, UNIT. ou DESC.", "SubTitulo"))
        coluna.addLayout(linha_acoes)
        self.atualizar_suspensas()

    # ------------------------------------------------------------- venda suspensa
    def atualizar_suspensas(self) -> None:
        from app.db.repositories import CarrinhoRepo

        quantidade = CarrinhoRepo(self.bd).quantidade()
        self.botao_retomar.setText(f"Retomar ({quantidade})" if quantidade else "Retomar")
        self.botao_retomar.setEnabled(quantidade > 0)

    def suspender(self) -> None:
        """Guarda o carrinho atual para retomar depois."""
        from app.db.repositories import CarrinhoRepo

        if not self.itens:
            QMessageBox.information(self.janela, "Carrinho vazio",
                                    "Adicione itens antes de suspender a venda.")
            return
        descricao, ok = QInputDialog.getText(
            self.janela, "Suspender venda",
            "Identificação para retomar depois (nome do cliente, apelido...):",
            text=self._descricao_suspensao())
        if not ok:
            return
        cliente_id = None
        if getattr(self, "combo_cliente", None) is not None:
            cliente_id = self.combo_cliente.currentData()
        try:
            identificador = CarrinhoRepo(self.bd).salvar(
                self.itens, int(cliente_id) if cliente_id else None,
                None, descricao.strip(), self.janela.usuario.get("nome", "sistema"))
        except ValueError as erro:
            QMessageBox.warning(self.janela, "Não foi possível suspender", str(erro))
            return
        self.limpar()
        self.atualizar_suspensas()
        QMessageBox.information(
            self.janela, "Venda suspensa",
            f"Carrinho #{identificador} guardado. Use 'Retomar' quando o cliente voltar.")

    def _descricao_suspensao(self) -> str:
        if getattr(self, "combo_cliente", None) is not None:
            return self.combo_cliente.currentText().split("  ·  ")[0]
        return ""

    def retomar(self) -> None:
        """Escolhe uma venda suspensa e traz o carrinho de volta."""
        from app.ui.dialogs import DialogoCarrinhosSuspensos

        dialogo = DialogoCarrinhosSuspensos(self.janela)
        if dialogo.exec() != QDialog.Accepted or not dialogo.carrinho:
            self.atualizar_suspensas()
            return
        dados = dialogo.carrinho
        self.definir_itens(dados["itens_venda"])
        if getattr(self, "combo_cliente", None) is not None and dados.get("cliente_id"):
            indice = self.combo_cliente.findData(int(dados["cliente_id"]))
            if indice >= 0:
                self.combo_cliente.setCurrentIndex(indice)
        from app.db.repositories import CarrinhoRepo

        CarrinhoRepo(self.bd).remover(int(dados["id"]))
        self.atualizar_suspensas()

    def instalar_atalhos(self, alvo: QWidget, finalizar=None) -> None:
        atalhos = [
            ("F2", lambda: (self.campo_codigo.setFocus(), self.campo_codigo.selectAll())),
            ("F3", lambda: (self.combo_produto.setFocus(),
                            self.combo_produto.lineEdit().selectAll())),
            ("Delete", self.remover),
            ("+", lambda: self.ajustar_quantidade(1)),
            ("-", lambda: self.ajustar_quantidade(-1)),
        ]
        if finalizar:
            atalhos.append(("F4", finalizar))
        for tecla, acao in atalhos:
            QShortcut(QKeySequence(tecla), alvo, activated=acao)

    # ------------------------------------------------------------- produtos
    def _recarregar_produtos(self) -> None:
        from PySide6.QtWidgets import QCompleter

        from app.db.repositories import KitRepo

        self._produtos = {p.id: p for p in ProdutoRepo(self.bd).listar()}
        self._kits = {k.id: k for k in KitRepo(self.bd).listar()}
        self.combo_produto.blockSignals(True)
        self.combo_produto.clear()
        for kit in self._kits.values():
            self.combo_produto.addItem(
                f"[KIT] {kit.nome}  ·  {utils.moeda(kit.preco)}  ·  "
                f"monta {kit.quantos_disponiveis}", ("kit", kit.id))
        for produto in self._produtos.values():
            codigo = f"[{produto.sku}] " if produto.sku else ""
            self.combo_produto.addItem(
                f"{codigo}{produto.nome}  ·  {utils.moeda(produto.preco_venda)}  ·  "
                f"saldo {produto.estoque:g}", ("produto", produto.id))
        self.combo_produto.blockSignals(False)
        completer = QCompleter(self.combo_produto.model(), self.combo_produto)
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        completer.setFilterMode(Qt.MatchContains)
        self.combo_produto.setCompleter(completer)

    def _montar_favoritos(self) -> None:
        while self.grade_favoritos.count():
            item = self.grade_favoritos.takeAt(0)
            widget = item.widget()
            if widget:
                widget.setParent(None)
                widget.deleteLater()
        produtos = regras_pdv.favoritos(self.bd)
        kits = regras_pdv.kits_em_destaque(self.bd)
        atalhos = [("kit", kit) for kit in kits] + [("produto", p) for p in produtos]
        for indice, (tipo, registro) in enumerate(atalhos):
            if tipo == "kit":
                rotulo_botao = f"KIT {registro.nome}"
                preco = utils.moeda(registro.preco)
                detalhe = f"monta {registro.quantos_disponiveis} · componentes: " + ", ".join(
                    f"{i.produto_nome} x{i.quantidade:g}" for i in registro.itens)
            else:
                rotulo_botao = registro.nome
                preco = utils.moeda(registro.preco_venda)
                detalhe = f"saldo {registro.estoque:g} {registro.unidade}"
            b = QPushButton(f"{rotulo_botao}\n{preco}")
            b.setCursor(Qt.PointingHandCursor)
            b.setMinimumHeight(46)
            b.setStyleSheet(
                f"QPushButton {{ background: {theme.cor('card')};"
                f" border: 1px solid {theme.cor('border')}; border-radius: 9px;"
                f" font-size: 11px; font-weight: 600; padding: 4px; text-align: center; }}"
                f"QPushButton:hover {{ background: {theme.cor('primary_l')};"
                f" border-color: {theme.cor('primary')}; }}")
            b.setToolTip(f"{rotulo_botao} · {detalhe}")
            if tipo == "kit":
                b.clicked.connect(lambda _, k=registro.id: self.adicionar_kit(k, 1))
            else:
                b.clicked.connect(lambda _, p=registro.id: self.adicionar_produto(p, 1))
            self.grade_favoritos.addWidget(b, indice // 4, indice % 4)

    def adicionar_por_codigo(self) -> None:
        codigo = self.campo_codigo.text().strip()
        if not codigo:
            return
        tipo, item = regras_pdv.buscar_item(codigo, self.bd)
        if tipo is None:
            QMessageBox.warning(
                self.janela, "Item não encontrado",
                f"Nenhum produto ou kit ativo corresponde a \"{codigo}\".\n"
                "Confira o código ou busque pelo nome na lista.")
            self.campo_codigo.selectAll()
            return
        if tipo == "kit":
            self.adicionar_kit(int(item.id), self.campo_quantidade.value())
        else:
            self.adicionar_produto(int(item.id), self.campo_quantidade.value())
        self.campo_codigo.clear()
        self.campo_codigo.setFocus()

    def adicionar(self) -> None:
        dados = self.combo_produto.currentData()
        if dados is None:
            QMessageBox.information(self.janela, "Item obrigatório",
                                    "Escolha um produto ou kit na lista para adicionar.")
            return
        tipo, identificador = dados
        if tipo == "kit":
            self.adicionar_kit(int(identificador), self.campo_quantidade.value())
        else:
            self.adicionar_produto(int(identificador), self.campo_quantidade.value())

    def adicionar_kit(self, kit_id: int, quantidade: float) -> None:
        from app.db.repositories import KitRepo

        kit = self._kits.get(kit_id) or KitRepo(self.bd).obter(kit_id)
        if kit is None:
            QMessageBox.warning(self.janela, "Kit indisponível", "Este kit não está mais ativo.")
            return
        existente = next((i for i in self.itens if i.kit_id == kit_id), None)
        if existente:
            existente.quantidade += quantidade
            alvo = self.itens.index(existente)
        else:
            self.itens.append(VendaItem(kit_id=kit_id, descricao=f"Kit {kit.nome}",
                                        quantidade=quantidade,
                                        preco_unitario=float(kit.preco)))
            alvo = len(self.itens) - 1
        self.campo_quantidade.setValue(1)
        self._atualizar_tabela()
        self.tabela.selectRow(alvo)
        self.mudou.emit()

    def adicionar_produto(self, produto_id: int, quantidade: float) -> None:
        produto = self._produtos.get(produto_id) or ProdutoRepo(self.bd).obter(produto_id)
        if produto is None:
            QMessageBox.warning(self.janela, "Produto indisponível",
                                "Este produto não está mais ativo.")
            return
        existente = next((i for i in self.itens if i.produto_id == produto_id), None)
        if existente:
            existente.quantidade += quantidade
            alvo = self.itens.index(existente)
        else:
            self.itens.append(VendaItem(produto_id=produto_id, descricao=produto.nome,
                                        quantidade=quantidade,
                                        preco_unitario=float(produto.preco_venda)))
            alvo = len(self.itens) - 1
        self.campo_quantidade.setValue(1)
        self._atualizar_tabela()
        self.tabela.selectRow(alvo)
        self.mudou.emit()

    # ------------------------------------------------------------- operações
    def _linha_selecionada(self) -> int | None:
        linha = self.tabela.currentRow()
        if 0 <= linha < len(self.itens):
            return linha
        return len(self.itens) - 1 if self.itens else None

    def remover(self) -> None:
        linha = self._linha_selecionada()
        if linha is None:
            return
        self.itens.pop(linha)
        self._atualizar_tabela()
        if self.itens:
            self.tabela.selectRow(min(linha, len(self.itens) - 1))
        self.mudou.emit()

    def limpar(self) -> None:
        self.itens.clear()
        self._atualizar_tabela()
        self.mudou.emit()

    def ajustar_quantidade(self, delta: float) -> None:
        linha = self._linha_selecionada()
        if linha is None:
            return
        item = self.itens[linha]
        item.quantidade = max(1.0, float(item.quantidade) + delta)
        self._atualizar_tabela()
        self.tabela.selectRow(linha)
        self.mudou.emit()

    def definir_itens(self, itens: list[VendaItem]) -> None:
        self.itens = list(itens)
        self._atualizar_tabela()
        self.mudou.emit()

    def subtotal(self) -> float:
        return round(sum(item.subtotal for item in self.itens), 2)

    def _celula_alterada(self, celula: QTableWidgetItem) -> None:
        if self._sincronizando:
            return
        linha, coluna = celula.row(), celula.column()
        if coluna not in EDITAVEIS or linha >= len(self.itens):
            return
        valor = para_numero(celula.text())
        if valor is None:
            self._atualizar_tabela()
            return
        item = self.itens[linha]
        if coluna == 1:
            item.quantidade = max(0.01, valor)
        elif coluna == 2:
            item.preco_unitario = max(0.0, valor)
        else:
            item.desconto = max(0.0, valor)
        self._atualizar_tabela()
        self.tabela.selectRow(linha)
        self.mudou.emit()

    def _atualizar_tabela(self) -> None:
        from app.db.repositories import KitRepo

        self._sincronizando = True
        self.tabela.setRowCount(0)
        for item in self.itens:
            linha = self.tabela.rowCount()
            self.tabela.insertRow(linha)
            nome = QTableWidgetItem(item.descricao)
            nome.setFlags(nome.flags() & ~Qt.ItemIsEditable)
            if item.eh_kit:
                nome.setForeground(QColor(theme.cor("purple")))
            self.tabela.setItem(linha, 0, nome)
            for coluna, texto in ((1, f"{item.quantidade:g}"),
                                  (2, f"{item.preco_unitario:.2f}".replace(".", ",")),
                                  (3, f"{item.desconto:.2f}".replace(".", ","))):
                celula = QTableWidgetItem(texto)
                celula.setTextAlignment(Qt.AlignCenter)
                self.tabela.setItem(linha, coluna, celula)
            subtotal = QTableWidgetItem(utils.moeda(item.subtotal))
            subtotal.setFlags(subtotal.flags() & ~Qt.ItemIsEditable)
            subtotal.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.tabela.setItem(linha, 4, subtotal)

            # a coluna de estoque mostra o saldo do produto ou quantos kits ainda montam
            texto_saldo = "—"
            negativo = False
            if item.eh_kit:
                kit = self._kits.get(item.kit_id) or KitRepo(self.bd).obter(int(item.kit_id))
                if kit:
                    monta = kit.quantos_disponiveis
                    texto_saldo = f"{monta} kit(s)"
                    negativo = monta < float(item.quantidade)
            elif item.produto_id:
                produto = (self._produtos.get(item.produto_id)
                           or ProdutoRepo(self.bd).obter(item.produto_id))
                if produto is not None:
                    saldo = float(produto.estoque) - float(item.quantidade)
                    texto_saldo = f"{saldo:g} {produto.unidade}"
                    negativo = saldo < 0
            celula_saldo = QTableWidgetItem(texto_saldo)
            celula_saldo.setFlags(celula_saldo.flags() & ~Qt.ItemIsEditable)
            celula_saldo.setTextAlignment(Qt.AlignCenter)
            if negativo:
                celula_saldo.setForeground(QColor(theme.cor("red")))
            self.tabela.setItem(linha, 5, celula_saldo)
        self._sincronizando = False


# =====================================================================  venda avulsa
class DialogoVenda(DialogoBase):
    """Venda de balcão: carrinho + fechamento em uma forma de pagamento."""

    def __init__(self, janela, agendamento=None, cliente_id: int | None = None,
                 venda_id: int | None = None):
        editando = venda_id is not None
        titulo = ("Vender produtos no atendimento" if agendamento else
                  "Editar venda" if editando else "Nova venda (PDV)")
        super().__init__(janela, titulo, 1080, 720)
        self.bd = janela.bd
        self.agendamento = agendamento
        self.venda_id = int(venda_id) if venda_id else None
        self.config_pdv = regras_pdv.configuracao(self.bd)

        corpo = QHBoxLayout()
        corpo.setSpacing(16)
        self.carrinho = CarrinhoProdutos(self.bd, janela)
        self.carrinho.mudou.connect(self._atualizar_totais)
        self.carrinho.instalar_atalhos(self, self._finalizar_pelo_atalho)
        corpo.addWidget(self.carrinho, 3)
        corpo.addWidget(self._montar_fechamento(cliente_id), 2)
        self.raiz.addLayout(corpo, 1)

        if editando:
            self._carregar_venda(self.venda_id)
        self._atualizar_totais()
        self.carrinho.campo_codigo.setFocus()

    # atalhos de compatibilidade (os testes e o painel da agenda usam estes nomes)
    @property
    def itens(self) -> list[VendaItem]:
        return self.carrinho.itens

    @property
    def tabela(self):
        return self.carrinho.tabela

    @property
    def campo_codigo(self):
        return self.carrinho.campo_codigo

    @property
    def campo_quantidade(self):
        return self.carrinho.campo_quantidade

    def _adicionar_por_codigo(self) -> None:
        self.carrinho.adicionar_por_codigo()

    def _adicionar(self) -> None:
        self.carrinho.adicionar()

    def _adicionar_produto(self, produto_id: int, quantidade: float) -> None:
        self.carrinho.adicionar_produto(produto_id, quantidade)

    def _ajustar_quantidade(self, delta: float) -> None:
        self.carrinho.ajustar_quantidade(delta)

    def _remover(self) -> None:
        self.carrinho.remover()

    def _limpar(self) -> None:
        self.carrinho.limpar()

    # ------------------------------------------------------------- fechamento
    def _montar_fechamento(self, cliente_id: int | None) -> Card:
        cartao = Card()
        cartao.setMinimumWidth(330)
        coluna = cartao.corpo()
        coluna.addWidget(rotulo("Fechamento", "TituloCard"))
        coluna.addWidget(Divisor())

        if self.agendamento:
            caixa = QLabel(f"<b>{self.agendamento.cliente_nome}</b><br>"
                           f"{self.agendamento.servico_nome or 'Atendimento'} · "
                           f"{utils.data_br(self.agendamento.inicio)} às "
                           f"{utils.hora_br(self.agendamento.inicio)}")
            caixa.setWordWrap(True)
            caixa.setStyleSheet(
                f"background: #F8FAFD; border: 1px solid {theme.cor('border2')};"
                f" border-radius: 10px; padding: 10px; color: {theme.cor('sub')};")
            coluna.addWidget(caixa)
            self.combo_cliente = None
        else:
            coluna.addWidget(rotulo("Cliente", "Rotulo"))
            self.combo_cliente = combo_clientes(self.bd, cliente_id)
            coluna.addWidget(self.combo_cliente)

        coluna.addWidget(rotulo("Forma de pagamento", "Rotulo"))
        self.combo_forma = QComboBox()
        self.combo_forma.addItems(config.FORMAS_PAGAMENTO)
        self.combo_forma.setMinimumHeight(38)
        coluna.addWidget(self.combo_forma)

        coluna.addWidget(rotulo("Situação", "Rotulo"))
        self.combo_situacao = QComboBox()
        self.combo_situacao.addItem("Recebido", "recebido")
        self.combo_situacao.addItem("A receber", "pendente")
        self.combo_situacao.setMinimumHeight(38)
        coluna.addWidget(self.combo_situacao)

        linha_desconto = QHBoxLayout()
        linha_desconto.setSpacing(8)
        self.campo_desconto = dinheiro()
        self.campo_desconto.valueChanged.connect(self._atualizar_totais)
        linha_desconto.addWidget(self.campo_desconto, 1)
        self.lb_desconto_pct = QLabel("0%")
        self.lb_desconto_pct.setStyleSheet("font-weight: 700;")
        linha_desconto.addWidget(self.lb_desconto_pct)
        coluna.addWidget(rotulo(f"Desconto (limite {self.config_pdv.desconto_maximo:.1f}%)", "Rotulo"))
        coluna.addLayout(linha_desconto)

        coluna.addWidget(rotulo("Observações", "Rotulo"))
        self.campo_obs = QLineEdit()
        self.campo_obs.setMinimumHeight(38)
        coluna.addWidget(self.campo_obs)

        coluna.addWidget(Divisor())
        self.lb_subtotal = QLabel("Subtotal: R$ 0,00")
        self.lb_subtotal.setStyleSheet(f"color: {theme.cor('sub')};")
        coluna.addWidget(self.lb_subtotal)
        linha_total = QHBoxLayout()
        linha_total.addWidget(rotulo("Total", "Rotulo"))
        linha_total.addStretch(1)
        self.lb_total = QLabel("R$ 0,00")
        self.lb_total.setStyleSheet("font-size: 26px; font-weight: 700;")
        linha_total.addWidget(self.lb_total)
        coluna.addLayout(linha_total)

        self.lb_aviso = QLabel("")
        self.lb_aviso.setWordWrap(True)
        self.lb_aviso.setStyleSheet(f"color: {theme.cor('amber')}; font-size: 11.5px;")
        coluna.addWidget(self.lb_aviso)
        coluna.addStretch(1)

        botoes = QHBoxLayout()
        cancelar = botao("Cancelar")
        cancelar.clicked.connect(self.reject)
        self.botao_finalizar = botao_primario("Finalizar venda (F4)", "check")
        self.botao_finalizar.clicked.connect(self.accept)
        botoes.addWidget(cancelar)
        botoes.addWidget(self.botao_finalizar)
        coluna.addLayout(botoes)
        return cartao

    def _atualizar_totais(self) -> None:
        subtotal = self.carrinho.subtotal()
        desconto = min(self.campo_desconto.value(), subtotal)
        total = max(0.0, subtotal - desconto)
        percentual = (desconto / subtotal * 100) if subtotal else 0.0
        self.lb_subtotal.setText(
            f"Subtotal: {utils.moeda(subtotal)}  ·  {len(self.itens)} item(ns)")
        self.lb_desconto_pct.setText(f"{percentual:.1f}%")
        acima = percentual > self.config_pdv.desconto_maximo
        self.lb_desconto_pct.setStyleSheet(
            f"font-weight: 700; color: {theme.cor('red') if acima else theme.cor('green')};")
        self.lb_total.setText(utils.moeda(total))

    def _finalizar_pelo_atalho(self) -> None:
        if self.itens:
            self.accept()

    def _carregar_venda(self, venda_id: int) -> None:
        venda = VendaRepo(self.bd).obter(venda_id)
        if venda is None:
            return
        self.carrinho.definir_itens(venda.itens)
        self.campo_desconto.setValue(float(venda.desconto))
        self.campo_obs.setText(venda.observacoes or "")
        indice = self.combo_forma.findText(venda.forma_pagamento)
        if indice >= 0:
            self.combo_forma.setCurrentIndex(indice)
        indice = self.combo_situacao.findData(venda.status)
        if indice >= 0:
            self.combo_situacao.setCurrentIndex(indice)
        if self.combo_cliente is not None and venda.cliente_id:
            indice = self.combo_cliente.findData(venda.cliente_id)
            if indice >= 0:
                self.combo_cliente.setCurrentIndex(indice)

    def accept(self) -> None:  # noqa: N802
        subtotal = self.carrinho.subtotal()
        resultado = regras_pdv.validar(self.bd, self.itens, self.campo_desconto.value(), subtotal)
        if not resultado.ok:
            self.aviso(resultado.titulo or "Venda não permitida", resultado.mensagem)
            return
        if resultado.exige_autorizacao:
            pedido = DialogoAutorizacao(
                self.janela, resultado.titulo, resultado.mensagem, resultado.detalhes,
                self.janela.usuario.get("nome", ""))
            if pedido.exec() != QDialog.Accepted:
                return
            regras_pdv.autorizar(self.bd, pedido.campo_usuario.text().strip(), pedido.motivo,
                                 " | ".join(resultado.detalhes), resultado.desconto_percentual)

        cliente_id = (self.agendamento.cliente_id if self.agendamento else
                      (self.combo_cliente.currentData() if self.combo_cliente else None))
        venda = Venda(
            id=self.venda_id,
            agendamento_id=self.agendamento.id if self.agendamento else None,
            cliente_id=int(cliente_id) if cliente_id else None,
            data=date.today().isoformat(),
            desconto=self.campo_desconto.value(),
            forma_pagamento=self.combo_forma.currentText(),
            status=self.combo_situacao.currentData(),
            observacoes=self.campo_obs.text().strip())
        try:
            if self.venda_id:
                VendaRepo(self.bd).atualizar(self.venda_id, venda, self.itens,
                                             self.janela.usuario.get("nome", "sistema"))
            else:
                self.venda_id = VendaRepo(self.bd).registrar(
                    venda, self.itens, True, self.janela.usuario.get("nome", "sistema"))
        except ValueError as erro:
            self.aviso("Não foi possível finalizar", str(erro))
            return
        self.salvo = True
        super().accept()


# =====================================================================  fechamento unificado
class DialogoFechamento(DialogoBase):
    """Conclui o atendimento e vende produtos no mesmo caixa.

    Permite dividir o pagamento entre formas e calcula o troco quando há dinheiro.
    """

    def __init__(self, janela, agendamento_id: int):
        from app.db.repositories import AgendamentoRepo

        super().__init__(janela, "Concluir atendimento e receber", 1120, 740)
        self.bd = janela.bd
        self.agendamento = AgendamentoRepo(self.bd).obter(agendamento_id)
        if self.agendamento is None:
            raise ValueError("Atendimento não encontrado.")
        self.config_pdv = regras_pdv.configuracao(self.bd)
        self.linhas_pagamento: list[dict] = []
        self.resultado: dict | None = None

        corpo = QHBoxLayout()
        corpo.setSpacing(16)

        esquerda = QVBoxLayout()
        esquerda.setSpacing(12)
        esquerda.addWidget(self._cartao_atendimento())
        self.carrinho = CarrinhoProdutos(self.bd, janela, "Produtos vendidos neste atendimento")
        self.carrinho.mudou.connect(self._atualizar_resumo)
        self.carrinho.instalar_atalhos(self, self._finalizar_pelo_atalho)
        esquerda.addWidget(self.carrinho, 1)
        corpo.addLayout(esquerda, 3)
        corpo.addWidget(self._cartao_pagamento(), 2)
        self.raiz.addLayout(corpo, 1)

        self._adicionar_linha_pagamento()
        self._atualizar_resumo()
        self.carrinho.campo_codigo.setFocus()

    # ------------------------------------------------------------- montagem
    def _cartao_atendimento(self) -> Card:
        cartao = Card()
        coluna = cartao.corpo()
        cabecalho = QHBoxLayout()
        cabecalho.addWidget(rotulo("Atendimento", "TituloCard"))
        cabecalho.addStretch(1)
        self.lb_situacao = rotulo("", "SubTitulo")
        cabecalho.addWidget(self.lb_situacao)
        coluna.addLayout(cabecalho)
        coluna.addWidget(Divisor())

        grade = QGridLayout()
        grade.setHorizontalSpacing(18)
        grade.setVerticalSpacing(6)
        dados = [
            ("Cliente", self.agendamento.cliente_nome),
            ("Telefone", utils.telefone_formatado(self.agendamento.cliente_telefone or "") or "—"),
            ("Serviço", self.agendamento.servico_nome or "Atendimento"),
            ("Profissional", self.agendamento.profissional_nome),
            ("Quando", f"{utils.data_br(self.agendamento.inicio)} às "
                       f"{utils.hora_br(self.agendamento.inicio)} "
                       f"({utils.duracao(self.agendamento.duracao_min)})"),
            ("Valor do serviço", utils.moeda(self.agendamento.valor_liquido)),
        ]
        for indice, (chave, valor) in enumerate(dados):
            linha, coluna_grid = divmod(indice, 2)
            grade.addWidget(rotulo(chave, "Rotulo"), linha, coluna_grid * 2)
            etiqueta = QLabel(valor)
            etiqueta.setStyleSheet("font-weight: 600;")
            grade.addWidget(etiqueta, linha, coluna_grid * 2 + 1)
        coluna.addLayout(grade)
        return cartao

    def _cartao_pagamento(self) -> Card:
        cartao = Card()
        cartao.setMinimumWidth(380)
        coluna = cartao.corpo()
        coluna.addWidget(rotulo("Pagamento", "TituloCard"))
        coluna.addWidget(rotulo("Divida entre as formas como o cliente pagar", "SubTitulo"))
        coluna.addWidget(Divisor())

        linha_desconto = QHBoxLayout()
        linha_desconto.setSpacing(8)
        self.campo_desconto = dinheiro()
        self.campo_desconto.valueChanged.connect(self._atualizar_resumo)
        linha_desconto.addWidget(self.campo_desconto, 1)
        self.lb_desconto_pct = QLabel("0%")
        self.lb_desconto_pct.setStyleSheet("font-weight: 700;")
        linha_desconto.addWidget(self.lb_desconto_pct)
        coluna.addWidget(rotulo(f"Desconto nos produtos (limite "
                                f"{self.config_pdv.desconto_maximo:.1f}%)", "Rotulo"))
        coluna.addLayout(linha_desconto)

        self.area_pagamentos = QScrollArea()
        self.area_pagamentos.setWidgetResizable(True)
        self.area_pagamentos.setMinimumHeight(150)
        self.area_pagamentos.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.area_pagamentos.setStyleSheet(
            f"QScrollArea {{ border: 1px solid {theme.cor('border2')}; border-radius: 10px;"
            f" background: #FBFCFE; }}")
        self.conteudo_pagamentos = QWidget()
        self.layout_pagamentos = QVBoxLayout(self.conteudo_pagamentos)
        self.layout_pagamentos.setContentsMargins(8, 8, 8, 8)
        self.layout_pagamentos.setSpacing(6)
        self.layout_pagamentos.addStretch(1)
        self.area_pagamentos.setWidget(self.conteudo_pagamentos)
        coluna.addWidget(self.area_pagamentos)

        linha_botoes = QHBoxLayout()
        adicionar = botao("Adicionar forma", "plus")
        adicionar.setToolTip("Divide o pagamento entre mais de uma forma")
        adicionar.clicked.connect(self._preencher_faltante)
        linha_botoes.addWidget(adicionar)
        linha_botoes.addStretch(1)
        coluna.addLayout(linha_botoes)

        coluna.addWidget(Divisor())
        self.lb_resumo = QLabel("")
        self.lb_resumo.setStyleSheet(f"color: {theme.cor('sub')};")
        coluna.addWidget(self.lb_resumo)

        linha_total = QHBoxLayout()
        linha_total.addWidget(rotulo("Total a receber", "Rotulo"))
        linha_total.addStretch(1)
        self.lb_total = QLabel("R$ 0,00")
        self.lb_total.setStyleSheet("font-size: 26px; font-weight: 700;")
        linha_total.addWidget(self.lb_total)
        coluna.addLayout(linha_total)

        self.lb_pago = QLabel("Pago: R$ 0,00")
        self.lb_pago.setStyleSheet(f"color: {theme.cor('sub')};")
        coluna.addWidget(self.lb_pago)
        self.lb_troco = QLabel("")
        self.lb_troco.setStyleSheet("font-weight: 700;")
        coluna.addWidget(self.lb_troco)

        self.campo_obs = QLineEdit()
        self.campo_obs.setMinimumHeight(36)
        self.campo_obs.setPlaceholderText("Observações do fechamento (opcional)")
        coluna.addWidget(self.campo_obs)
        coluna.addStretch(1)

        botoes = QHBoxLayout()
        cancelar = botao("Cancelar")
        cancelar.clicked.connect(self.reject)
        self.botao_concluir = botao_primario("Concluir e receber (F4)", "check")
        self.botao_concluir.clicked.connect(self.accept)
        botoes.addWidget(cancelar)
        botoes.addWidget(self.botao_concluir)
        coluna.addLayout(botoes)
        return cartao

    # ------------------------------------------------------------- pagamentos
    def _adicionar_linha_pagamento(self, preencher_restante: bool = False) -> None:
        widget = QWidget()
        linha = QHBoxLayout(widget)
        linha.setContentsMargins(0, 0, 0, 0)
        linha.setSpacing(6)

        combo = QComboBox()
        combo.addItems(config.FORMAS_PAGAMENTO)
        combo.setMinimumHeight(36)
        combo.setMinimumWidth(104)
        linha.addWidget(combo, 1)

        valor = dinheiro()
        valor.setMinimumHeight(36)
        valor.setMinimumWidth(112)
        valor.setMaximumWidth(150)
        linha.addWidget(valor, 1)

        remover = botao("", "x")
        remover.setFixedWidth(32)
        remover.setToolTip("Remover esta forma de pagamento")
        linha.addWidget(remover)

        registro = {"widget": widget, "forma": combo, "valor": valor, "remover": remover}
        remover.clicked.connect(lambda: self._remover_linha(registro))
        valor.valueChanged.connect(self._atualizar_resumo)
        combo.currentIndexChanged.connect(self._atualizar_resumo)

        self.layout_pagamentos.insertWidget(self.layout_pagamentos.count() - 1, widget)
        self.linhas_pagamento.append(registro)

        if preencher_restante:
            restante = self._restante()
            if restante > 0:
                valor.setValue(restante)
        self._atualizar_resumo()

    def _preencher_faltante(self) -> None:
        """Completa a primeira forma ainda zerada; se todas têm valor, cria outra linha."""
        restante = self._restante()
        for registro in self.linhas_pagamento:
            if registro["valor"].value() <= 0:
                registro["valor"].setValue(restante if restante > 0 else 0.0)
                self._atualizar_resumo()
                return
        self._adicionar_linha_pagamento(True)

    def _remover_linha(self, registro: dict) -> None:
        if len(self.linhas_pagamento) <= 1:
            QMessageBox.information(self, "Uma forma é obrigatória",
                                    "Mantenha ao menos uma forma de pagamento.")
            return
        self.linhas_pagamento.remove(registro)
        registro["widget"].setParent(None)
        registro["widget"].deleteLater()
        self._atualizar_resumo()

    def _pagamentos(self) -> list[tuple[str, float]]:
        return [(registro["forma"].currentText(), registro["valor"].value())
                for registro in self.linhas_pagamento]

    def _restante(self) -> float:
        resumo = servico_fechamento.resumo(
            self.agendamento, self.carrinho.itens, self.campo_desconto.value())
        pago = sum(valor for _, valor in self._pagamentos())
        return round(max(0.0, resumo.total - pago), 2)

    def _atualizar_resumo(self) -> None:
        resumo = servico_fechamento.resumo(
            self.agendamento, self.carrinho.itens, self.campo_desconto.value())
        subtotal_produtos = self.carrinho.subtotal()
        percentual = (resumo.desconto / subtotal_produtos * 100) if subtotal_produtos else 0.0
        self.lb_desconto_pct.setText(f"{percentual:.1f}%")
        acima = percentual > self.config_pdv.desconto_maximo
        self.lb_desconto_pct.setStyleSheet(
            f"font-weight: 700; color: {theme.cor('red') if acima else theme.cor('green')};")
        self.lb_situacao.setText(f"Situação atual: {self.agendamento.status.replace('_', ' ')}")
        self.lb_resumo.setText(
            f"Serviço {utils.moeda(resumo.servicos)}  +  Produtos {utils.moeda(resumo.produtos)}"
            + (f"  −  Desconto {utils.moeda(resumo.desconto)}" if resumo.desconto else ""))
        self.lb_total.setText(utils.moeda(resumo.total))

        conferencia = servico_fechamento.validar_pagamentos(self._pagamentos(), resumo.total)
        self.lb_pago.setText(
            f"Pago: {utils.moeda(conferencia.pago)} em {len(self._pagamentos())} forma(s)")
        if conferencia.troco > 0:
            self.lb_troco.setText(f"Troco: {utils.moeda(conferencia.troco)}")
            self.lb_troco.setStyleSheet(f"font-weight: 700; color: {theme.cor('primary')};")
        elif conferencia.falta > 0:
            self.lb_troco.setText(f"Falta: {utils.moeda(conferencia.falta)}")
            self.lb_troco.setStyleSheet(f"font-weight: 700; color: {theme.cor('amber')};")
        else:
            self.lb_troco.setText("Pagamento completo")
            self.lb_troco.setStyleSheet(f"font-weight: 700; color: {theme.cor('green')};")

    def _finalizar_pelo_atalho(self) -> None:
        self.accept()

    # ------------------------------------------------------------- gravação
    def accept(self) -> None:  # noqa: N802
        resumo = servico_fechamento.resumo(
            self.agendamento, self.carrinho.itens, self.campo_desconto.value())
        conferencia = servico_fechamento.validar_pagamentos(self._pagamentos(), resumo.total)
        if not conferencia.ok:
            self.aviso("Pagamento incompleto", conferencia.mensagem)
            return

        validacao = regras_pdv.validar(self.bd, self.carrinho.itens,
                                       self.campo_desconto.value(),
                                       self.carrinho.subtotal())
        if not validacao.ok:
            self.aviso(validacao.titulo or "Venda não permitida", validacao.mensagem)
            return
        if validacao.exige_autorizacao:
            pedido = DialogoAutorizacao(
                self.janela, validacao.titulo, validacao.mensagem, validacao.detalhes,
                self.janela.usuario.get("nome", ""))
            if pedido.exec() != QDialog.Accepted:
                return
            regras_pdv.autorizar(self.bd, pedido.campo_usuario.text().strip(), pedido.motivo,
                                 " | ".join(validacao.detalhes), validacao.desconto_percentual)

        try:
            self.resultado = servico_fechamento.registrar(
                self.bd, int(self.agendamento.id), self.carrinho.itens,
                self.campo_desconto.value(), self._pagamentos(), True,
                self.janela.usuario.get("nome", "sistema"), self.campo_obs.text().strip())
        except ValueError as erro:
            self.aviso("Não foi possível concluir", str(erro))
            return
        self.salvo = True
        super().accept()

    def perguntar_impressao(self) -> None:
        """Oferece imprimir o recibo logo após o fechamento."""
        if self.resultado is None:
            return
        resposta = QMessageBox.question(
            self.janela, "Fechamento concluído",
            f"Total {utils.moeda(self.resultado['total'])} recebido"
            + (f" · troco {utils.moeda(self.resultado['troco'])}" if self.resultado["troco"] else "")
            + ".\n\nDeseja imprimir o recibo do atendimento?")
        if resposta != QMessageBox.Yes:
            return
        try:
            html, agendamento = impressao.recibo_do_agendamento(
                self.bd, int(self.agendamento.id))
            impressao.imprimir(self.janela, html, f"Recibo — {agendamento.cliente_nome}")
        except Exception as erro:  # noqa: BLE001
            QMessageBox.warning(
                self.janela, "Não foi possível imprimir",
                f"{erro}\n\nO recibo pode ser gerado depois, em Agendamentos → Imprimir recibo.")


# =====================================================================  lista de vendas
class DialogoVendasDoDia(DialogoBase):
    """Conferência das vendas do período, com itens, cancelamento e comprovante."""

    def __init__(self, janela, inicio: date | None = None, fim: date | None = None):
        super().__init__(janela, "Vendas de produtos", 1000, 720)
        self.bd = janela.bd
        self.repo = VendaRepo(self.bd)
        self.inicio = inicio or date.today()
        self.fim = fim or date.today()

        filtros = QHBoxLayout()
        filtros.setSpacing(8)
        self.campo_inicio = QDateEdit(QDate.fromString(self.inicio.isoformat(), Qt.ISODate))
        self.campo_fim = QDateEdit(QDate.fromString(self.fim.isoformat(), Qt.ISODate))
        for campo in (self.campo_inicio, self.campo_fim):
            campo.setCalendarPopup(True)
            campo.setDisplayFormat("dd/MM/yyyy")
            campo.setMinimumHeight(36)
            campo.dateChanged.connect(self._recarregar)
        filtros.addWidget(rotulo("De", "Rotulo"))
        filtros.addWidget(self.campo_inicio)
        filtros.addWidget(rotulo("até", "Rotulo"))
        filtros.addWidget(self.campo_fim)
        filtros.addStretch(1)
        self.lb_resumo = QLabel("")
        self.lb_resumo.setObjectName("SubTitulo")
        filtros.addWidget(self.lb_resumo)

        cartao = Card()
        cartao.corpo().addLayout(filtros)
        cartao.corpo().addWidget(Divisor())

        self.tabela = QTableWidget(0, 6)
        self.tabela.setHorizontalHeaderLabels(
            ["VENDA", "DATA", "CLIENTE", "ITENS", "FORMA", "TOTAL"])
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.setShowGrid(False)
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabela.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tabela.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tabela.verticalHeader().setDefaultSectionSize(44)
        self.tabela.itemSelectionChanged.connect(self._mostrar_itens)
        cartao.corpo().addWidget(self.tabela, 3)

        cartao.corpo().addWidget(rotulo("Itens da venda selecionada", "Rotulo"))
        self.tabela_itens = QTableWidget(0, 4)
        self.tabela_itens.setHorizontalHeaderLabels(["PRODUTO", "QTD", "UNITÁRIO", "SUBTOTAL"])
        self.tabela_itens.verticalHeader().setVisible(False)
        self.tabela_itens.setShowGrid(False)
        self.tabela_itens.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabela_itens.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tabela_itens.verticalHeader().setDefaultSectionSize(36)
        cartao.corpo().addWidget(self.tabela_itens, 2)
        self.raiz.addWidget(cartao, 1)

        rodape = QHBoxLayout()
        self.botao_cancelar_venda = botao("Cancelar venda", "x", "Perigo")
        self.botao_cancelar_venda.setToolTip("Cancela a venda e devolve os itens ao estoque")
        self.botao_cancelar_venda.clicked.connect(self._cancelar_venda)
        self.botao_editar = botao("Editar venda", "edit")
        self.botao_editar.clicked.connect(self._editar_venda)
        self.botao_imprimir = botao("Imprimir comprovante", "printer")
        self.botao_imprimir.clicked.connect(self._imprimir_comprovante)
        self.botao_pdf = botao("Salvar PDF", "download")
        self.botao_pdf.clicked.connect(self._salvar_comprovante)
        rodape.addWidget(self.botao_cancelar_venda)
        rodape.addWidget(self.botao_editar)
        rodape.addWidget(self.botao_imprimir)
        rodape.addWidget(self.botao_pdf)
        rodape.addStretch(1)
        fechar = botao("Fechar")
        fechar.clicked.connect(self.reject)
        rodape.addWidget(fechar)
        self.raiz.addLayout(rodape)

        self._vendas: list[Venda] = []
        self._recarregar()

    def _recarregar(self) -> None:
        self.inicio = self.campo_inicio.date().toPython()
        self.fim = self.campo_fim.date().toPython()
        self._vendas = self.repo.listar(self.inicio, self.fim, limite=500)
        resumo = self.repo.resumo(self.inicio, self.fim)
        self.lb_resumo.setText(
            f"{resumo['quantidade']} venda(s) · {utils.moeda(resumo['total'])} · "
            f"desconto {utils.moeda(resumo['desconto'])}")

        self.tabela.setRowCount(0)
        for venda in self._vendas:
            linha = self.tabela.rowCount()
            self.tabela.insertRow(linha)
            self.tabela.setItem(linha, 0, QTableWidgetItem(f"#{venda.id}"))
            self.tabela.setItem(linha, 1, QTableWidgetItem(utils.data_br(venda.data)))
            self.tabela.setItem(linha, 2, QTableWidgetItem(venda.cliente_nome or "Consumidor final"))
            self.tabela.setItem(linha, 3, QTableWidgetItem(str(len(self.repo.itens(int(venda.id))))))
            self.tabela.setItem(linha, 4, QTableWidgetItem(venda.forma_pagamento))
            celula = QTableWidgetItem(utils.moeda(venda.total))
            celula.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            if venda.status == "cancelado":
                celula.setForeground(QColor(theme.cor("red")))
            self.tabela.setItem(linha, 5, celula)
        if self._vendas:
            self.tabela.selectRow(0)
        else:
            self.tabela_itens.setRowCount(0)

    def _venda_selecionada(self) -> Venda | None:
        linha = self.tabela.currentRow()
        if 0 <= linha < len(self._vendas):
            return self._vendas[linha]
        return None

    def _mostrar_itens(self) -> None:
        venda = self._venda_selecionada()
        self.tabela_itens.setRowCount(0)
        if venda is None:
            return
        for item in self.repo.itens(int(venda.id)):
            linha = self.tabela_itens.rowCount()
            self.tabela_itens.insertRow(linha)
            self.tabela_itens.setItem(linha, 0, QTableWidgetItem(item.descricao))
            self.tabela_itens.setItem(linha, 1, QTableWidgetItem(f"{item.quantidade:g}"))
            celula = QTableWidgetItem(utils.moeda(item.preco_unitario))
            celula.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.tabela_itens.setItem(linha, 2, celula)
            celula = QTableWidgetItem(utils.moeda(item.subtotal))
            celula.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.tabela_itens.setItem(linha, 3, celula)
        self.botao_cancelar_venda.setEnabled(venda.status != "cancelado")

    # ------------------------------------------------------------- ações
    def _cancelar_venda(self) -> None:
        venda = self._venda_selecionada()
        if venda is None:
            QMessageBox.information(self, "Selecione uma venda", "Escolha a venda na lista.")
            return
        detalhes = [f"{item.descricao}: {item.quantidade:g} un voltam ao estoque"
                    for item in self.repo.itens(int(venda.id))]
        pedido = DialogoAutorizacao(
            self.janela, "Cancelar venda",
            f"A venda #{venda.id} de {utils.moeda(venda.total)} será cancelada e os produtos "
            f"voltam ao estoque. Confirme quem autoriza e o motivo.",
            detalhes, self.janela.usuario.get("nome", ""), "Cancelar venda")
        if pedido.exec() != QDialog.Accepted:
            return
        try:
            regras_pdv.cancelar_venda(self.bd, int(venda.id), pedido.motivo,
                                      pedido.campo_usuario.text().strip())
        except ValueError as erro:
            QMessageBox.warning(self, "Não foi possível cancelar", str(erro))
            return
        self._recarregar()
        self.salvo = True

    def _editar_venda(self) -> None:
        venda = self._venda_selecionada()
        if venda is None or venda.status == "cancelado":
            QMessageBox.information(self, "Selecione uma venda ativa",
                                    "Vendas canceladas não podem ser editadas.")
            return
        dialogo = DialogoVenda(self.janela, venda_id=int(venda.id))
        if dialogo.exec() == QDialog.Accepted:
            self._recarregar()
            self.salvo = True

    def _comprovante(self) -> tuple[str, Venda] | None:
        venda = self._venda_selecionada()
        if venda is None:
            QMessageBox.information(self, "Selecione uma venda", "Escolha a venda na lista.")
            return None
        html = impressao.recibo_venda_html(
            self.repo.obter(int(venda.id)), impressao.empresas_dados(self.bd))
        return html, venda

    def _imprimir_comprovante(self) -> None:
        dados = self._comprovante()
        if dados is None:
            return
        html, venda = dados
        try:
            if impressao.imprimir(self.janela, html, f"Comprovante da venda #{venda.id}"):
                self.salvo = True
        except Exception as erro:  # noqa: BLE001
            QMessageBox.warning(self, "Não foi possível imprimir",
                                f"{erro}\n\nUse 'Salvar PDF' como alternativa.")

    def _salvar_comprovante(self) -> None:
        from pathlib import Path

        from PySide6.QtWidgets import QFileDialog

        dados = self._comprovante()
        if dados is None:
            return
        html, venda = dados
        caminho, _ = QFileDialog.getSaveFileName(
            self, "Salvar comprovante em PDF", str(Path.home() / f"venda_{venda.id}.pdf"),
            "PDF (*.pdf)")
        if not caminho:
            return
        impressao.salvar_pdf(html, caminho)
        QMessageBox.information(self, "Comprovante salvo", f"Arquivo criado em:\n{caminho}")
