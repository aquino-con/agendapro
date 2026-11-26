# -*- coding: utf-8 -*-
"""Serviços: catálogo com duração, preço e cor usada na agenda."""
from __future__ import annotations

from datetime import date, timedelta

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QMessageBox, QVBoxLayout, QWidget

from app import utils
from app.db.repositories import ServicoRepo
from app.ui import theme
from app.ui.dialogs import DialogoServico
from app.ui.pagina import Pagina
from app.ui.widgets import (
    Card, CabecalhoCard, Chip, Divisor, botao, campo_busca, item, tabela,
)


class PaginaServicos(Pagina):
    titulo = "Serviços"
    subtitulo = ""
    acao_principal = "Novo serviço"
    icone_acao = "plus"

    def __init__(self, janela, pai: QWidget | None = None):
        super().__init__(janela, pai)
        self.repo = ServicoRepo(self.bd)

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(24, 20, 24, 20)
        raiz.setSpacing(14)

        barra = QHBoxLayout()
        self.busca = campo_busca("Buscar serviço...", 320)
        self.busca.textChanged.connect(lambda _: self.atualizar())
        barra.addWidget(self.busca)
        barra.addStretch(1)
        self.btn_editar = botao("Editar serviço", "edit")
        self.btn_editar.clicked.connect(self._editar)
        barra.addWidget(self.btn_editar)
        raiz.addLayout(barra)

        cartao = Card()
        cabecalho = CabecalhoCard("Catálogo de serviços", "Usado no agendamento e nos relatórios")
        self.lb_total = QLabel("")
        self.lb_total.setObjectName("SubTitulo")
        cabecalho.adicionar(self.lb_total)
        cartao.corpo().addWidget(cabecalho)
        self.tabela = tabela(["SERVIÇO", "DURAÇÃO", "PREÇO", "COR NA AGENDA", "ATENDIMENTOS (30 DIAS)"],
                             [220, 100, 100, 160, 150])
        self.tabela.doubleClicked.connect(lambda _: self._editar())
        cartao.corpo().addWidget(self.tabela, 1)
        raiz.addWidget(cartao, 1)

    def atualizar(self) -> None:
        busca = self.busca.text().strip().lower()
        servicos = [s for s in self.repo.listar(False) if busca in s.nome.lower()]
        periodo = (date.today() - timedelta(days=30), date.today())
        ranking = {linha["nome"]: linha["quantidade"]
                   for linha in self.repo.mais_procurados(*periodo, limite=50)}

        self.subtitulo = f"{len(servicos)} serviço(s) cadastrado(s)"
        self.janela.superior.definir(self.titulo, self.subtitulo, self.acao_principal, self.icone_acao)
        self.lb_total.setText(self.subtitulo)

        self.tabela.setRowCount(0)
        for servico in servicos:
            linha = self.tabela.rowCount()
            self.tabela.insertRow(linha)
            nome = item(servico.nome, True)
            nome.setData(Qt.UserRole, servico.id)
            self.tabela.setItem(linha, 0, nome)
            self.tabela.setItem(linha, 1, item(utils.duracao(servico.duracao_min)))
            self.tabela.setItem(linha, 2, item(utils.moeda(servico.preco), True,
                                               alinhamento=Qt.AlignRight | Qt.AlignVCenter))
            marcador = Chip("Ativo" if servico.ativo else "Inativo", servico.cor,
                            utils.fundo_suave(servico.cor, 0.88), True)
            self.tabela.setCellWidget(linha, 3, marcador)
            self.tabela.setItem(linha, 4, item(str(ranking.get(servico.nome, 0))))

    def _selecionado(self) -> int | None:
        linha = self.tabela.currentRow()
        if linha < 0:
            return None
        celula = self.tabela.item(linha, 0)
        return celula.data(Qt.UserRole) if celula else None

    def _editar(self) -> None:
        identificador = self._selecionado()
        if not identificador:
            QMessageBox.information(self, "Selecione um serviço", "Escolha um serviço na lista.")
            return
        dialogo = DialogoServico(self.janela, int(identificador))
        if dialogo.exec() == QDialog.Accepted:
            self.janela.atualizar_tudo()

    def executar_acao_principal(self) -> None:
        dialogo = DialogoServico(self.janela)
        if dialogo.exec() == QDialog.Accepted:
            self.janela.atualizar_tudo()
