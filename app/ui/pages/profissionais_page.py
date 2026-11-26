# -*- coding: utf-8 -*-
"""Profissionais: equipe, comissão e desempenho no período."""
from __future__ import annotations

from datetime import date, timedelta

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QMessageBox, QVBoxLayout, QWidget

from app import utils
from app.db.repositories import ProfissionalRepo
from app.ui import theme
from app.ui.charts import BarraProgresso
from app.ui.dialogs import DialogoProfissional
from app.ui.pagina import Pagina
from app.ui.widgets import Card, CabecalhoCard, Divisor, botao, item, tabela


class PaginaProfissionais(Pagina):
    titulo = "Profissionais"
    subtitulo = ""
    acao_principal = "Novo profissional"
    icone_acao = "plus"

    def __init__(self, janela, pai: QWidget | None = None):
        super().__init__(janela, pai)
        self.repo = ProfissionalRepo(self.bd)

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(24, 20, 24, 20)
        raiz.setSpacing(14)

        barra = QHBoxLayout()
        self.lb_periodo = QLabel("")
        self.lb_periodo.setObjectName("SubTitulo")
        barra.addWidget(self.lb_periodo)
        barra.addStretch(1)
        self.btn_editar = botao("Editar profissional", "edit")
        self.btn_editar.clicked.connect(self._editar)
        barra.addWidget(self.btn_editar)
        raiz.addLayout(barra)

        corpo = QHBoxLayout()
        corpo.setSpacing(16)

        cartao = Card()
        cabecalho = CabecalhoCard("Equipe", "Ative ou desative conforme a escala")
        self.lb_total = QLabel("")
        self.lb_total.setObjectName("SubTitulo")
        cabecalho.adicionar(self.lb_total)
        cartao.corpo().addWidget(cabecalho)
        self.tabela = tabela(["NOME", "FUNÇÃO", "CONTATO", "COMISSÃO", "ATENDIMENTOS", "SITUAÇÃO"],
                             [160, 105, 125, 80, 85, 75])
        self.tabela.doubleClicked.connect(lambda _: self._editar())
        cartao.corpo().addWidget(self.tabela, 1)
        corpo.addWidget(cartao, 3)

        self.cartao_desempenho = Card()
        self.cartao_desempenho.corpo().addWidget(
            CabecalhoCard("Desempenho (30 dias)", "Atendimentos e ocupação por profissional"))
        self.cartao_desempenho.corpo().addWidget(Divisor())
        self.layout_desempenho = QVBoxLayout()
        self.layout_desempenho.setSpacing(10)
        self.cartao_desempenho.corpo().addLayout(self.layout_desempenho)
        self.cartao_desempenho.corpo().addStretch(1)
        self.cartao_desempenho.setMinimumWidth(360)
        corpo.addWidget(self.cartao_desempenho, 2)
        raiz.addLayout(corpo, 1)

    def atualizar(self) -> None:
        profissionais = self.repo.listar(False)
        inicio = date.today() - timedelta(days=30)
        desempenho = {linha["id"]: linha for linha in self.repo.desempenho(inicio, date.today())}

        self.subtitulo = f"{len(profissionais)} profissional(is) cadastrado(s)"
        self.janela.superior.definir(self.titulo, self.subtitulo, self.acao_principal, self.icone_acao)
        self.lb_total.setText(self.subtitulo)
        self.lb_periodo.setText(f"Período analisado: {utils.data_br(inicio)} a {utils.data_br(date.today())}")

        self.tabela.setRowCount(0)
        for profissional in profissionais:
            linha = self.tabela.rowCount()
            self.tabela.insertRow(linha)
            nome = item(profissional.nome, True)
            nome.setData(Qt.UserRole, profissional.id)
            self.tabela.setItem(linha, 0, nome)
            self.tabela.setItem(linha, 1, item(profissional.cargo or "—"))
            self.tabela.setItem(linha, 2, item(
                f"{utils.telefone_formatado(profissional.telefone)}\n{profissional.email or ''}".strip()))
            self.tabela.setItem(linha, 3, item(f"{profissional.comissao_pct:.0f}%"))
            dados = desempenho.get(profissional.id, {})
            self.tabela.setItem(linha, 4, item(str(dados.get("atendimentos", 0))))
            self.tabela.setItem(linha, 5, item("Ativo" if profissional.ativo else "Inativo",
                                               cor=theme.cor("green") if profissional.ativo else theme.cor("muted")))

        while self.layout_desempenho.count():
            item_layout = self.layout_desempenho.takeAt(0)
            widget = item_layout.widget()
            if widget:
                widget.setParent(None)
                widget.deleteLater()
        maximo = max([linha.get("atendimentos", 0) for linha in desempenho.values()] or [1]) or 1
        for linha in sorted(desempenho.values(), key=lambda r: -r.get("atendimentos", 0)):
            bloco = QWidget()
            coluna = QVBoxLayout(bloco)
            coluna.setContentsMargins(0, 0, 0, 0)
            coluna.setSpacing(2)
            topo = QHBoxLayout()
            nome = QLabel(linha["nome"])
            nome.setStyleSheet("font-weight: 600;")
            receita = QLabel(utils.moeda(linha.get("receita", 0)))
            receita.setStyleSheet("font-weight: 700;")
            topo.addWidget(nome)
            topo.addStretch(1)
            topo.addWidget(receita)
            coluna.addLayout(topo)
            coluna.addWidget(BarraProgresso(
                linha.get("cargo") or "Profissional",
                float(linha.get("atendimentos", 0)), float(maximo), linha.get("cor") or theme.cor("primary"),
                f"{linha.get('atendimentos', 0)} atendimento(s) · "
                f"{utils.duracao(linha.get('minutos', 0))} de agenda"))
            self.layout_desempenho.addWidget(bloco)

    def _selecionado(self) -> int | None:
        linha = self.tabela.currentRow()
        if linha < 0:
            return None
        celula = self.tabela.item(linha, 0)
        return celula.data(Qt.UserRole) if celula else None

    def _editar(self) -> None:
        identificador = self._selecionado()
        if not identificador:
            QMessageBox.information(self, "Selecione um profissional",
                                    "Escolha um profissional na lista.")
            return
        dialogo = DialogoProfissional(self.janela, int(identificador))
        if dialogo.exec() == QDialog.Accepted:
            self.janela.atualizar_tudo()

    def executar_acao_principal(self) -> None:
        dialogo = DialogoProfissional(self.janela)
        if dialogo.exec() == QDialog.Accepted:
            self.janela.atualizar_tudo()
