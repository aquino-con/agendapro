# -*- coding: utf-8 -*-
"""Financeiro: receitas, despesas, metas e lançamentos."""
from __future__ import annotations

import calendar
from datetime import date, timedelta

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QDialog, QHBoxLayout, QLabel, QMessageBox, QVBoxLayout, QWidget,
)

from app import utils
from app.db.repositories import FinanceiroRepo, ProfissionalRepo
from app.ui import theme
from app.ui.charts import GraficoBarrasDuplas, GraficoRosca, Legenda
from app.ui.dialogs import DialogoDespesa, DialogoPagamento
from app.ui.pagina import Pagina
from app.ui.widgets import (
    Card, CabecalhoCard, Chip, Divisor, KpiCard, botao, botao_primario, item, tabela,
)

PERIODOS = ["Mês atual", "Mês anterior", "Últimos 30 dias", "Últimos 90 dias", "Ano atual"]


class PaginaFinanceiro(Pagina):
    titulo = "Financeiro"
    subtitulo = ""
    acao_principal = "Registrar recebimento"
    icone_acao = "money"

    def __init__(self, janela, pai: QWidget | None = None):
        super().__init__(janela, pai)
        self.repo = FinanceiroRepo(self.bd)

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(24, 20, 24, 20)
        raiz.setSpacing(14)

        barra = QHBoxLayout()
        self.combo_periodo = QComboBox()
        self.combo_periodo.addItems(PERIODOS)
        self.combo_periodo.setMinimumWidth(180)
        self.combo_periodo.currentIndexChanged.connect(lambda _: self.atualizar())
        barra.addWidget(self.combo_periodo)
        barra.addStretch(1)
        self.btn_despesa = botao("Nova despesa", "money")
        self.btn_despesa.clicked.connect(self._nova_despesa)
        barra.addWidget(self.btn_despesa)
        raiz.addLayout(barra)

        self.linha_kpis = QHBoxLayout()
        self.linha_kpis.setSpacing(16)
        self.kpi_receita = KpiCard("Receita do período", "R$ 0,00", "money", "", "green")
        self.kpi_despesa = KpiCard("Despesas", "R$ 0,00", "chart", "", "red")
        self.kpi_lucro = KpiCard("Lucro líquido", "R$ 0,00", "money", "", "primary")
        self.kpi_ticket = KpiCard("Ticket médio", "R$ 0,00", "clock", "", "purple")
        for kpi in (self.kpi_receita, self.kpi_despesa, self.kpi_lucro, self.kpi_ticket):
            self.linha_kpis.addWidget(kpi, 1)
        raiz.addLayout(self.linha_kpis)

        corpo = QHBoxLayout()
        corpo.setSpacing(16)

        coluna_esquerda = QVBoxLayout()
        coluna_esquerda.setSpacing(16)

        cartao_fluxo = Card()
        cabecalho = CabecalhoCard("Receitas x Despesas", "Últimos 6 meses")
        self.legenda = Legenda([("Receitas", theme.cor("primary")), ("Despesas", "#DDE7F7")])
        cabecalho.adicionar(self.legenda)
        cartao_fluxo.corpo().addWidget(cabecalho)
        self.grafico = GraficoBarrasDuplas(altura=210)
        cartao_fluxo.corpo().addWidget(self.grafico)
        cartao_fluxo.setMinimumHeight(340)
        coluna_esquerda.addWidget(cartao_fluxo, 1)

        cartao_lanc = Card()
        self.cab_lanc = CabecalhoCard("Últimos lançamentos", "Entradas e saídas registradas")
        cartao_lanc.corpo().addWidget(self.cab_lanc)
        self.tabela = tabela(["DESCRIÇÃO", "CATEGORIA", "DATA", "VALOR"], [320, 160, 110, 130])
        self.tabela.verticalHeader().setDefaultSectionSize(44)
        cartao_lanc.corpo().addWidget(self.tabela, 1)
        cartao_lanc.setMinimumHeight(300)
        coluna_esquerda.addWidget(cartao_lanc, 1)
        corpo.addLayout(coluna_esquerda, 3)

        coluna_direita = QVBoxLayout()
        coluna_direita.setSpacing(16)

        cartao_formas = Card()
        cartao_formas.corpo().addWidget(
            CabecalhoCard("Formas de pagamento", "Distribuição do período"))
        self.rosca = GraficoRosca(altura=190)
        cartao_formas.corpo().addWidget(self.rosca)
        self.layout_formas = QVBoxLayout()
        self.layout_formas.setSpacing(4)
        cartao_formas.corpo().addLayout(self.layout_formas)
        coluna_direita.addWidget(cartao_formas)

        cartao_metas = Card()
        cartao_metas.corpo().addWidget(CabecalhoCard("Metas do mês", "Acompanhamento automático"))
        cartao_metas.corpo().addWidget(Divisor())
        self.layout_metas = QVBoxLayout()
        self.layout_metas.setSpacing(8)
        cartao_metas.corpo().addLayout(self.layout_metas)
        coluna_direita.addWidget(cartao_metas, 1)
        corpo.addLayout(coluna_direita, 2)
        raiz.addLayout(corpo, 1)

    # ------------------------------------------------------------- período
    def _periodo(self) -> tuple[date, date]:
        hoje = date.today()
        escolha = self.combo_periodo.currentText()
        if escolha == "Mês anterior":
            primeiro = hoje.replace(day=1) - timedelta(days=1)
            return primeiro.replace(day=1), primeiro
        if escolha == "Últimos 30 dias":
            return hoje - timedelta(days=29), hoje
        if escolha == "Últimos 90 dias":
            return hoje - timedelta(days=89), hoje
        if escolha == "Ano atual":
            return date(hoje.year, 1, 1), date(hoje.year, 12, 31)
        return hoje.replace(day=1), date(hoje.year, hoje.month,
                                         calendar.monthrange(hoje.year, hoje.month)[1])

    # ------------------------------------------------------------- dados
    def atualizar(self) -> None:
        inicio, fim = self._periodo()
        resumo = self.repo.resumo(inicio, fim)

        self.subtitulo = f"{utils.data_br(inicio)} a {utils.data_br(fim)}"
        self.janela.superior.definir(self.titulo, self.subtitulo, self.acao_principal, self.icone_acao)

        self.kpi_receita.atualizar(utils.moeda(resumo.receita),
                                   f"{resumo.atendimentos} atendimento(s)", "flat")
        self.kpi_despesa.atualizar(utils.moeda(resumo.despesas),
                                   f"{resumo.margem:.0f}% de margem", "flat")
        self.kpi_lucro.atualizar(utils.moeda(resumo.lucro),
                                 "lucro do período" if resumo.lucro >= 0 else "prejuízo", "flat")
        self.kpi_ticket.atualizar(utils.moeda(resumo.ticket_medio),
                                  f"recebido {utils.moeda(resumo.recebido)}", "flat")

        # gráfico de fluxo
        fluxo = self.repo.fluxo_mensal(6)
        self.grafico.definir([
            (utils.MESES[linha["mes"].month - 1][:3].capitalize(),
             linha["receita"], linha["despesa"]) for linha in fluxo])

        # formas de pagamento
        formas = self.repo.por_forma_pagamento(inicio, fim)
        total = sum(linha["total"] for linha in formas) or 1
        paleta = [theme.cor("primary"), theme.cor("purple"), theme.cor("teal"),
                  theme.cor("amber"), theme.cor("pink")]
        self.rosca.definir(
            [(linha["forma"], linha["total"], paleta[i % len(paleta)])
             for i, linha in enumerate(formas)],
            utils.moeda_curta(total).replace("R$ ", ""), "no período")
        while self.layout_formas.count():
            item_layout = self.layout_formas.takeAt(0)
            widget = item_layout.widget()
            if widget:
                widget.setParent(None)
                widget.deleteLater()
        for i, linha in enumerate(formas):
            self.layout_formas.addWidget(self._linha_forma(
                linha["forma"], linha["total"] / total, paleta[i % len(paleta)]))

        # metas
        while self.layout_metas.count():
            item_layout = self.layout_metas.takeAt(0)
            widget = item_layout.widget()
            if widget:
                widget.setParent(None)
                widget.deleteLater()
        mes_atual = date.today().replace(day=1)
        resumo_mes = self.repo.resumo(mes_atual, date.today())
        metas = [
            ("Receita do mês", resumo_mes.receita, 22000.0, theme.cor("primary")),
            ("Despesas dentro do previsto", 7000.0 - resumo_mes.despesas, 7000.0, theme.cor("green")),
            ("Ticket médio", resumo_mes.ticket_medio, 150.0, theme.cor("purple")),
        ]
        for nome, valor, alvo, cor in metas:
            from app.ui.charts import BarraProgresso

            self.layout_metas.addWidget(BarraProgresso(
                nome, max(0.0, valor), alvo, cor,
                f"{utils.moeda(valor) if 'Ticket' not in nome else utils.moeda(valor)} de {utils.moeda(alvo)}"))

        # lançamentos
        lancamentos = self.repo.lancamentos(14)
        self.tabela.setRowCount(0)
        for lancamento in lancamentos:
            linha = self.tabela.rowCount()
            self.tabela.insertRow(linha)
            descricao = item(lancamento["descricao"], True)
            self.tabela.setItem(linha, 0, descricao)
            self.tabela.setItem(linha, 1, item(lancamento["categoria"]))
            self.tabela.setItem(linha, 2, item(utils.data_br(lancamento["data"])))
            receita = lancamento["tipo"] == "receita"
            self.tabela.setItem(linha, 3, item(
                ("+ " if receita else "- ") + utils.moeda(abs(lancamento["valor"])), True,
                cor=theme.cor("green") if receita else theme.cor("red"),
                alinhamento=Qt.AlignRight | Qt.AlignVCenter))

    def _linha_forma(self, nome: str, fracao: float, cor: str) -> QWidget:
        widget = QWidget()
        linha = QHBoxLayout(widget)
        linha.setContentsMargins(0, 0, 0, 0)
        marcador = QLabel()
        marcador.setFixedSize(10, 10)
        marcador.setStyleSheet(f"background: {cor}; border-radius: 5px;")
        linha.addWidget(marcador)
        rotulo = QLabel(nome)
        rotulo.setStyleSheet(f"color: {theme.cor('sub')};")
        linha.addWidget(rotulo)
        linha.addStretch(1)
        percentual = QLabel(f"{fracao * 100:.0f}%")
        percentual.setStyleSheet("font-weight: 700;")
        linha.addWidget(percentual)
        return widget

    # ------------------------------------------------------------- ações
    def executar_acao_principal(self) -> None:
        inicio, fim = self._periodo()
        pendentes = self.repo.recebiveis(inicio, fim)
        agendamento = pendentes[0] if pendentes else None
        if agendamento is None:
            resposta = QMessageBox.question(
                self, "Nenhum valor em aberto",
                "Não há atendimentos concluídos sem pagamento.\n\nRegistrar um recebimento avulso?")
            if resposta != QMessageBox.Yes:
                return
        dialogo = DialogoPagamento(self.janela, agendamento)
        if dialogo.exec() == QDialog.Accepted:
            self.janela.atualizar_tudo()

    def _nova_despesa(self) -> None:
        dialogo = DialogoDespesa(self.janela)
        if dialogo.exec() == QDialog.Accepted:
            self.janela.atualizar_tudo()
