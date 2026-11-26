# -*- coding: utf-8 -*-
"""Página base compartilhada pelas telas do sistema."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QScrollArea, QVBoxLayout, QWidget


class Pagina(QWidget):
    """Toda tela herda daqui: título, subtítulo e ação principal da barra superior."""

    titulo = "AgendaPro"
    subtitulo = ""
    acao_principal = "Novo agendamento"
    icone_acao = "plus"

    def __init__(self, janela, pai: QWidget | None = None):
        super().__init__(pai)
        self.janela = janela
        self.bd = janela.bd

    def atualizar(self) -> None:  # pragma: no cover - sobrescrito nas telas
        """Recarrega os dados do banco. Chamado ao abrir a tela e ao salvar algo."""

    def executar_acao_principal(self) -> None:  # pragma: no cover
        """O que o botão principal da barra superior faz nesta tela."""


class PaginaRolavel(Pagina):
    """Página com rolagem vertical — evita cortes em telas menores."""

    def __init__(self, janela, pai: QWidget | None = None):
        super().__init__(janela, pai)
        externo = QVBoxLayout(self)
        externo.setContentsMargins(0, 0, 0, 0)
        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        interno = QWidget()
        interno.setObjectName("ConteudoRolavel")
        interno.setStyleSheet("QWidget#ConteudoRolavel { background: transparent; }")
        self.corpo = QVBoxLayout(interno)
        self.corpo.setContentsMargins(24, 20, 24, 24)
        self.corpo.setSpacing(16)
        self.area.setWidget(interno)
        externo.addWidget(self.area)
