# -*- coding: utf-8 -*-
"""Componentes visuais reutilizáveis (cartões, chips, KPIs, tabelas...)."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QAbstractItemView, QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QPushButton, QSizePolicy, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from app.ui import icons, theme


# ------------------------------------------------------------------ utilidades
def sombra(widget: QWidget, blur: int = 18, dy: int = 3, alpha: int = 26) -> None:
    efeito = QGraphicsDropShadowEffect(widget)
    efeito.setBlurRadius(blur)
    efeito.setOffset(0, dy)
    efeito.setColor(QColor(15, 27, 45, alpha))
    widget.setGraphicsEffect(efeito)


def rotulo(texto: str, objeto: str = "SubTitulo", pai: QWidget | None = None) -> QLabel:
    lb = QLabel(texto, pai)
    lb.setObjectName(objeto)
    return lb


def limpar_layout(layout, manter_final: bool = False) -> None:
    """Remove (de verdade) os widgets de um layout, desanexando antes do delete.

    Sem o `setParent(None)` o widget só sai da tela no próximo ciclo do laço de
    eventos, o que deixa restos visíveis quando a tela é redesenhada na hora.
    """
    minimo = 1 if manter_final else 0
    while layout.count() > minimo:
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.setParent(None)
            widget.deleteLater()
            continue
        sub = item.layout()
        if sub is not None:
            limpar_layout(sub)


# ------------------------------------------------------------------ cartão
class Card(QFrame):
    """Cartão branco com borda suave e sombra, igual ao mockup aprovado."""

    def __init__(self, pai: QWidget | None = None, raio: int = 14, com_sombra: bool = True):
        super().__init__(pai)
        self.setObjectName("Card")
        self.setStyleSheet(
            f"QFrame#Card {{ background: {theme.cor('card')};"
            f" border: 1px solid {theme.cor('border')}; border-radius: {raio}px; }}")
        if com_sombra:
            sombra(self)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(20, 18, 20, 18)
        self._layout.setSpacing(10)

    def corpo(self) -> QVBoxLayout:
        return self._layout


class CabecalhoCard(QWidget):
    """Título + subtítulo + área opcional à direita."""

    def __init__(self, titulo: str, subtitulo: str = "", pai: QWidget | None = None):
        super().__init__(pai)
        linha = QHBoxLayout(self)
        linha.setContentsMargins(0, 0, 0, 0)
        linha.setSpacing(10)
        coluna = QVBoxLayout()
        coluna.setContentsMargins(0, 0, 0, 0)
        coluna.setSpacing(2)
        coluna.addWidget(rotulo(titulo, "TituloCard"))
        if subtitulo:
            coluna.addWidget(rotulo(subtitulo, "SubTitulo"))
        linha.addLayout(coluna)
        linha.addStretch(1)
        self.linha = linha

    def adicionar(self, widget: QWidget) -> None:
        self.linha.addWidget(widget)


class Divisor(QFrame):
    def __init__(self, pai: QWidget | None = None):
        super().__init__(pai)
        self.setFixedHeight(1)
        self.setStyleSheet(f"background: {theme.cor('border2')}; border: none;")


# ------------------------------------------------------------------ chips
class Chip(QLabel):
    """Etiqueta arredondada colorida (status, tags, categorias)."""

    def __init__(self, texto: str, cor: str | None = None, fundo: str | None = None,
                 com_ponto: bool = True, pai: QWidget | None = None):
        super().__init__(pai)
        self.setAlignment(Qt.AlignCenter)
        self.aplicar(texto, cor, fundo, com_ponto)

    def aplicar(self, texto: str, cor: str | None, fundo: str | None, com_ponto: bool = True) -> None:
        cor = cor or theme.cor("sub")
        fundo = fundo or theme.cor("border2")
        marca = "●  " if com_ponto else ""
        self.setText(f"{marca}{texto}")
        self.setStyleSheet(
            f"QLabel {{ color: {cor}; background: {fundo}; border-radius: 11px;"
            f" padding: 3px 12px; font-size: 11px; font-weight: 700; }}")
        self.setFixedHeight(23)


class ChipStatus(Chip):
    def __init__(self, status: str, pai: QWidget | None = None):
        cor, fundo, rotulo_txt = theme.cor_status(status)
        super().__init__(rotulo_txt, cor, fundo, True, pai)


class Avatar(QLabel):
    def __init__(self, iniciais: str, cor_texto: str | None = None, cor_fundo: str | None = None,
                 tamanho: int = 36, pai: QWidget | None = None):
        super().__init__(pai)
        self.setFixedSize(tamanho, tamanho)
        self.definir(iniciais, cor_texto, cor_fundo, tamanho)

    def definir(self, iniciais: str, cor_texto: str | None = None,
                cor_fundo: str | None = None, tamanho: int | None = None) -> None:
        tamanho = tamanho or self.width() or 36
        self.setPixmap(icons.avatar_pixmap(
            iniciais, cor_fundo or theme.cor("primary_l"), cor_texto or theme.cor("primary"), tamanho))


# ------------------------------------------------------------------ botões
def botao_primario(texto: str, icone: str | None = None) -> QPushButton:
    b = QPushButton(texto)
    b.setObjectName("Primario")
    b.setCursor(Qt.PointingHandCursor)
    b.setMinimumHeight(38)
    if icone:
        b.setIcon(icons.icone(icone, "#FFFFFF", 18))
        b.setIconSize(QSize(18, 18))
    return b


def botao(texto: str, icone: str | None = None, objeto: str | None = None) -> QPushButton:
    b = QPushButton(texto)
    if objeto:
        b.setObjectName(objeto)
    b.setCursor(Qt.PointingHandCursor)
    b.setMinimumHeight(38)
    if icone:
        b.setIcon(icons.icone(icone, theme.cor("sub"), 18))
        b.setIconSize(QSize(18, 18))
    return b


def campo_busca(placeholder: str = "Buscar...", largura: int = 300) -> QLineEdit:
    campo = QLineEdit()
    campo.setObjectName("Busca")
    campo.setPlaceholderText(placeholder)
    campo.setClearButtonEnabled(True)
    campo.setMinimumHeight(36)
    campo.setFixedWidth(largura)
    campo.addAction(icons.icone("search", theme.cor("muted"), 16), QLineEdit.LeadingPosition)
    return campo


class Segmentado(QWidget):
    """Controle segmentado (Dia | Semana | Mês)."""

    mudou = Signal(str)

    def __init__(self, opcoes: list[str], atual: str | None = None, pai: QWidget | None = None):
        super().__init__(pai)
        self.setStyleSheet(
            f"QWidget {{ background: #F1F4F8; border-radius: 10px; }}")
        linha = QHBoxLayout(self)
        linha.setContentsMargins(4, 4, 4, 4)
        linha.setSpacing(2)
        self._botoes: dict[str, QPushButton] = {}
        for opcao in opcoes:
            b = QPushButton(opcao)
            b.setObjectName("Segmento")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setMinimumWidth(74)
            if opcao == (atual or opcoes[0]):
                b.setChecked(True)
            b.clicked.connect(lambda _, o=opcao: self._selecionar(o))
            linha.addWidget(b)
            self._botoes[opcao] = b

    def _selecionar(self, opcao: str) -> None:
        for nome, b in self._botoes.items():
            b.setChecked(nome == opcao)
        self.mudou.emit(opcao)

    def valor(self) -> str:
        return next((n for n, b in self._botoes.items() if b.isChecked()), "")

    def definir(self, opcao: str) -> None:
        self._selecionar(opcao)


# ------------------------------------------------------------------ KPI
class KpiCard(Card):
    def __init__(self, rotulo_txt: str, valor: str, icone: str = "calendar",
                 delta: str = "", tom: str = "primary", delta_tom: str = "up",
                 pai: QWidget | None = None):
        super().__init__(pai)
        self.cor_tom = tom
        self.cor_delta = delta_tom
        linha = QHBoxLayout()
        linha.setSpacing(14)
        self.caixa_icone = QLabel()
        self.caixa_icone.setFixedSize(38, 38)
        self.caixa_icone.setAlignment(Qt.AlignCenter)
        self.caixa_icone.setPixmap(icons.pixmap(icone, theme.cor_tom(tom)[0], 20))
        self.caixa_icone.setStyleSheet(
            f"background: {theme.cor_tom(tom)[1]}; border-radius: 11px;")
        linha.addWidget(self.caixa_icone)
        coluna = QVBoxLayout()
        coluna.setSpacing(2)
        self.lb_rotulo = rotulo(rotulo_txt, "SubTitulo")
        self.lb_valor = rotulo(valor, "ValorKpi")
        coluna.addWidget(self.lb_rotulo)
        coluna.addWidget(self.lb_valor)
        linha.addLayout(coluna)
        linha.addStretch(1)
        self.chip = Chip(delta, theme.cor("green"), theme.cor("green_l"), False) if delta else None
        if self.chip:
            linha.addWidget(self.chip, 0, Qt.AlignBottom)
        self.corpo().addLayout(linha)
        self.setMinimumHeight(104)

    def atualizar(self, valor: str, delta: str | None = None, delta_tom: str | None = None) -> None:
        self.lb_valor.setText(valor)
        if self.chip is not None and delta is not None:
            tom = delta_tom or self.cor_delta
            cores = {"up": ("green", "green_l"), "down": ("red", "red_l"), "flat": ("sub", "border2")}
            c, f = cores.get(tom, cores["flat"])
            self.chip.aplicar(delta, theme.cor(c), theme.cor(f), False)


# ------------------------------------------------------------------ tabelas
def tabela(colunas: list[str], larguras: list[int] | None = None) -> QTableWidget:
    t = QTableWidget(0, len(colunas))
    t.setHorizontalHeaderLabels(colunas)
    t.verticalHeader().setVisible(False)
    t.setShowGrid(False)
    t.setAlternatingRowColors(False)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setSelectionMode(QAbstractItemView.SingleSelection)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setFocusPolicy(Qt.NoFocus)
    t.horizontalHeader().setHighlightSections(False)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
    t.verticalHeader().setDefaultSectionSize(56)
    if larguras:
        for i, largura in enumerate(larguras):
            # a ordem importa: primeiro fixa a política, depois define a largura
            t.horizontalHeader().setSectionResizeMode(i, QHeaderView.Fixed)
            t.setColumnWidth(i, largura)
        # a última coluna absorve a sobra, evitando faixa vazia à direita
        t.horizontalHeader().setStretchLastSection(True)
    return t


def item(texto: str, negrito: bool = False, cor: str | None = None,
         alinhamento=Qt.AlignLeft | Qt.AlignVCenter) -> QTableWidgetItem:
    celula = QTableWidgetItem(texto)
    celula.setTextAlignment(alinhamento)
    if negrito:
        fonte = QFont()
        fonte.setBold(True)
        celula.setFont(fonte)
    if cor:
        celula.setForeground(QColor(cor))
    return celula


class EstadoVazio(QWidget):
    """Aviso amigável quando não há dados para mostrar."""

    def __init__(self, icone: str, titulo: str, texto: str = "", pai: QWidget | None = None):
        super().__init__(pai)
        coluna = QVBoxLayout(self)
        coluna.setAlignment(Qt.AlignCenter)
        coluna.setSpacing(8)
        figura = QLabel()
        figura.setPixmap(icons.pixmap(icone, theme.cor("muted"), 42))
        figura.setAlignment(Qt.AlignCenter)
        coluna.addWidget(figura)
        lb_titulo = rotulo(titulo, "TituloCard")
        lb_titulo.setAlignment(Qt.AlignCenter)
        coluna.addWidget(lb_titulo)
        if texto:
            lb = rotulo(texto, "SubTitulo")
            lb.setAlignment(Qt.AlignCenter)
            lb.setWordWrap(True)
            coluna.addWidget(lb)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)


class LinhaInfo(QWidget):
    """Linha 'rótulo .......... valor' do resumo lateral."""

    def __init__(self, rotulo_txt: str, valor: str = "", pai: QWidget | None = None):
        super().__init__(pai)
        linha = QHBoxLayout(self)
        linha.setContentsMargins(0, 0, 0, 0)
        self.lb_rotulo = rotulo(rotulo_txt, "SubTitulo")
        self.lb_valor = QLabel(valor)
        self.lb_valor.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.lb_valor.setStyleSheet("font-weight: 600;")
        linha.addWidget(self.lb_rotulo)
        linha.addStretch(1)
        linha.addWidget(self.lb_valor)
        self.setFixedHeight(28)

    def definir(self, valor: str) -> None:
        self.lb_valor.setText(valor)
