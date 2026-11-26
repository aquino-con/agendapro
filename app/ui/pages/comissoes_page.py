# -*- coding: utf-8 -*-
"""Comissões: fechamento do período, vendas por forma de pagamento e conferência."""
from __future__ import annotations

import calendar
from datetime import date, timedelta
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFileDialog, QHBoxLayout, QLabel, QMessageBox, QVBoxLayout, QWidget,
)

from app import config, utils
from app.db.repositories import FinanceiroRepo, VendaRepo
from app.services import backup, comissoes as servico_comissoes, impressao
from app.ui import theme
from app.ui.charts import GraficoBarras, GraficoRosca
from app.ui.pagina import Pagina
from app.ui.widgets import (
    Avatar, Card, CabecalhoCard, Chip, Divisor, KpiCard, botao, botao_primario,
    item, limpar_layout, rotulo, tabela,
)

PERIODOS = ["Mês atual", "Mês anterior", "Últimos 30 dias", "Ano atual"]


class PaginaComissoes(Pagina):
    titulo = "Comissões"
    subtitulo = ""
    acao_principal = "Exportar folha"
    icone_acao = "download"

    def __init__(self, janela, pai: QWidget | None = None):
        super().__init__(janela, pai)
        self.vendas = VendaRepo(self.bd)
        self.financeiro = FinanceiroRepo(self.bd)
        self.resumo: servico_comissoes.ResumoComissoes | None = None

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(24, 20, 24, 20)
        raiz.setSpacing(14)

        barra = QHBoxLayout()
        barra.setSpacing(8)
        self.combo_periodo = QComboBox()
        self.combo_periodo.addItems(PERIODOS)
        self.combo_periodo.setMinimumWidth(180)
        self.combo_periodo.currentIndexChanged.connect(lambda _: self.atualizar())
        barra.addWidget(self.combo_periodo)
        barra.addStretch(1)

        self.btn_detalhe = botao("Conferir lançamentos", "list")
        self.btn_detalhe.clicked.connect(self._mostrar_detalhe)
        barra.addWidget(self.btn_detalhe)

        self.btn_pdf = botao("Salvar folha em PDF", "download")
        self.btn_pdf.clicked.connect(self._salvar_pdf)
        barra.addWidget(self.btn_pdf)

        self.btn_csv = botao("Exportar CSV", "download")
        self.btn_csv.clicked.connect(self._exportar)
        barra.addWidget(self.btn_csv)
        raiz.addLayout(barra)

        self.linha_kpis = QHBoxLayout()
        self.linha_kpis.setSpacing(16)
        self.kpi_atendimentos = KpiCard("Atendimentos concluídos", "0", "calendar", "", "primary")
        self.kpi_servicos = KpiCard("Receita de serviços", "R$ 0,00", "money", "", "green")
        self.kpi_produtos = KpiCard("Produtos no atendimento", "R$ 0,00", "box", "", "purple")
        self.kpi_comissao = KpiCard("Comissões a pagar", "R$ 0,00", "chart", "", "amber")
        for kpi in (self.kpi_atendimentos, self.kpi_servicos, self.kpi_produtos, self.kpi_comissao):
            self.linha_kpis.addWidget(kpi, 1)
        raiz.addLayout(self.linha_kpis)

        corpo = QHBoxLayout()
        corpo.setSpacing(16)

        self.cartao_tabela = Card()
        cabecalho = CabecalhoCard("Comissão por profissional", "Serviços concluídos e produtos do atendimento")
        self.lb_periodo = QLabel("")
        self.lb_periodo.setObjectName("SubTitulo")
        cabecalho.adicionar(self.lb_periodo)
        self.cartao_tabela.corpo().addWidget(cabecalho)
        self.tabela = tabela(
            ["PROFISSIONAL", "ATEND.", "SERVIÇOS", "COM. SERV.", "VENDAS", "PRODUTOS",
             "COM. PROD.", "TOTAL"],
            [142, 52, 84, 84, 62, 84, 84, 88])
        self.tabela.itemSelectionChanged.connect(self._mostrar_detalhe_curto)
        self.cartao_tabela.corpo().addWidget(self.tabela, 1)
        self.lb_aviso = QLabel("")
        self.lb_aviso.setWordWrap(True)
        self.lb_aviso.setObjectName("SubTitulo")
        self.cartao_tabela.corpo().addWidget(self.lb_aviso)
        corpo.addWidget(self.cartao_tabela, 4)

        direita = QVBoxLayout()
        direita.setSpacing(16)

        cartao_formas = Card()
        cartao_formas.corpo().addWidget(
            CabecalhoCard("Recebido por forma", "Entradas do período"))
        self.rosca = GraficoRosca(altura=170)
        cartao_formas.corpo().addWidget(self.rosca)
        self.layout_formas = QVBoxLayout()
        self.layout_formas.setSpacing(4)
        cartao_formas.corpo().addLayout(self.layout_formas)
        direita.addWidget(cartao_formas)

        cartao_vendas = Card()
        cartao_vendas.corpo().addWidget(
            CabecalhoCard("Vendas por dia", "Produtos vendidos no período"))
        self.grafico_vendas = GraficoBarras(altura=160, mostrar_valores=False)
        cartao_vendas.corpo().addWidget(self.grafico_vendas)
        direita.addWidget(cartao_vendas, 1)
        corpo.addLayout(direita, 2)
        raiz.addLayout(corpo, 1)

    # ------------------------------------------------------------- período
    def _periodo(self) -> tuple[date, date]:
        hoje = date.today()
        escolha = self.combo_periodo.currentText()
        if escolha == "Mês anterior":
            ultimo = hoje.replace(day=1) - timedelta(days=1)
            return ultimo.replace(day=1), ultimo
        if escolha == "Últimos 30 dias":
            return hoje - timedelta(days=29), hoje
        if escolha == "Ano atual":
            return date(hoje.year, 1, 1), hoje
        return hoje.replace(day=1), hoje

    # ------------------------------------------------------------- dados
    def atualizar(self) -> None:
        inicio, fim = self._periodo()
        self.resumo = servico_comissoes.fechamento(self.bd, inicio, fim)

        self.subtitulo = f"{utils.data_br(inicio)} a {utils.data_br(fim)}"
        self.janela.superior.definir(self.titulo, self.subtitulo, self.acao_principal, self.icone_acao)
        self.lb_periodo.setText(f"Período: {self.subtitulo}")

        self.kpi_atendimentos.atualizar(
            str(self.resumo.atendimentos),
            f"{len([p for p in self.resumo.profissionais if p.atendimentos or p.vendas])} "
            f"profissional(is) com movimento", "flat")
        self.kpi_servicos.atualizar(utils.moeda(self.resumo.receita_servicos),
                                    f"comissão {utils.moeda(self.resumo.comissao_servicos)}", "flat")
        self.kpi_produtos.atualizar(utils.moeda(self.resumo.receita_produtos),
                                    f"comissão {utils.moeda(self.resumo.comissao_produtos)}", "flat")
        self.kpi_comissao.atualizar(utils.moeda(self.resumo.total_comissao),
                                    "total a repassar", "flat")

        self.tabela.setRowCount(0)
        for linha_dados in self.resumo.profissionais:
            if not (linha_dados.atendimentos or linha_dados.vendas):
                continue
            linha = self.tabela.rowCount()
            self.tabela.insertRow(linha)
            self.tabela.setItem(linha, 0, item(linha_dados.nome, True))
            self.tabela.setItem(linha, 1, item(str(linha_dados.atendimentos),
                                               alinhamento=Qt.AlignRight | Qt.AlignVCenter))
            self.tabela.setItem(linha, 2, item(utils.moeda(linha_dados.receita_servicos),
                                               alinhamento=Qt.AlignRight | Qt.AlignVCenter))
            celula_comissao = item(utils.moeda(linha_dados.comissao_servicos),
                                   alinhamento=Qt.AlignRight | Qt.AlignVCenter)
            celula_comissao.setToolTip(f"{linha_dados.percentual_servicos:.1f}% sobre os serviços")
            self.tabela.setItem(linha, 3, celula_comissao)
            self.tabela.setItem(linha, 4, item(str(linha_dados.vendas),
                                               alinhamento=Qt.AlignRight | Qt.AlignVCenter))
            self.tabela.setItem(linha, 5, item(utils.moeda(linha_dados.receita_produtos),
                                               alinhamento=Qt.AlignRight | Qt.AlignVCenter))
            celula_produto = item(utils.moeda(linha_dados.comissao_produtos),
                                  alinhamento=Qt.AlignRight | Qt.AlignVCenter)
            celula_produto.setToolTip(f"{linha_dados.percentual_produtos:.1f}% sobre os produtos")
            self.tabela.setItem(linha, 6, celula_produto)
            self.tabela.setItem(linha, 7, item(utils.moeda(linha_dados.total_comissao), True,
                                               cor=theme.cor("primary"),
                                               alinhamento=Qt.AlignRight | Qt.AlignVCenter))
            self.tabela.item(linha, 0).setData(Qt.UserRole, linha_dados.profissional_id)

        sem_percentual = servico_comissoes.sem_percentual_de_produto(self.bd)
        mensagens = []
        if sem_percentual:
            mensagens.append(
                "Sem percentual de produto definido: " + ", ".join(sem_percentual[:4])
                + " — ajuste em Profissionais para a comissão de produtos ser calculada.")
        mensagens.append(
            "Vendas de balcão sem atendimento não geram comissão (são receita da loja).")
        self.lb_aviso.setText("  ".join(mensagens))

        self._montar_formas(inicio, fim)
        self._montar_grafico_vendas(inicio, fim)
        if self.tabela.rowCount():
            self.tabela.selectRow(0)
        self._mostrar_detalhe_curto()

    def _montar_formas(self, inicio: date, fim: date) -> None:
        limpar_layout(self.layout_formas)
        formas = self.financeiro.por_forma_pagamento(inicio, fim)
        total = sum(linha["total"] for linha in formas) or 1
        paleta = [theme.cor("primary"), theme.cor("purple"), theme.cor("teal"),
                  theme.cor("amber"), theme.cor("pink")]
        self.rosca.definir(
            [(linha["forma"], linha["total"], paleta[i % len(paleta)])
             for i, linha in enumerate(formas)],
            utils.moeda_curta(total), "no período")
        for i, linha in enumerate(formas):
            widget = QWidget()
            coluna = QHBoxLayout(widget)
            coluna.setContentsMargins(0, 0, 0, 0)
            marcador = QLabel()
            marcador.setFixedSize(10, 10)
            marcador.setStyleSheet(
                f"background: {paleta[i % len(paleta)]}; border-radius: 5px;")
            coluna.addWidget(marcador)
            coluna.addWidget(rotulo(linha["forma"], "SubTitulo"))
            coluna.addStretch(1)
            percentual = QLabel(f"{linha['total'] / total * 100:.0f}%")
            percentual.setStyleSheet("font-weight: 700;")
            coluna.addWidget(percentual)
            self.layout_formas.addWidget(widget)

    def _montar_grafico_vendas(self, inicio: date, fim: date) -> None:
        vendas = self.vendas.listar(inicio, fim, limite=1000)
        por_dia: dict[str, float] = {}
        for venda in vendas:
            if venda.status == "cancelado":
                continue
            por_dia[venda.data] = por_dia.get(venda.data, 0.0) + float(venda.total)
        dados: list[tuple[str, float]] = []
        dia = inicio
        while dia <= fim and len(dados) < 31:
            dados.append((f"{dia.day:02d}", por_dia.get(dia.isoformat(), 0.0)))
            dia += timedelta(days=1)
        self.grafico_vendas.definir(dados, max(range(len(dados)), key=lambda i: dados[i][1])
                                    if dados else -1,
                                    theme.cor("primary"), "#BFD3F8",
                                    lambda v: utils.moeda(v).replace("R$ ", ""))

    # ------------------------------------------------------------- detalhe
    def _profissional_selecionado(self) -> int | None:
        linha = self.tabela.currentRow()
        if linha < 0:
            return None
        celula = self.tabela.item(linha, 0)
        return celula.data(Qt.UserRole) if celula else None

    def _mostrar_detalhe_curto(self) -> None:
        """Resumo do profissional selecionado no rodapé do cartão."""
        identificador = self._profissional_selecionado()
        if identificador is None or self.resumo is None:
            return
        dados = next((p for p in self.resumo.profissionais
                      if p.profissional_id == identificador), None)
        if dados is None:
            return
        self.lb_aviso.setText(
            f"{dados.nome}: {dados.atendimentos} atendimento(s) · "
            f"receita total {utils.moeda(dados.total_receita)} · "
            f"comissão {utils.moeda(dados.total_comissao)} "
            f"({dados.percentual_efetivo:.1f}% efetivo).")

    def _mostrar_detalhe(self) -> None:
        identificador = self._profissional_selecionado()
        if identificador is None or self.resumo is None:
            QMessageBox.information(self, "Selecione um profissional",
                                    "Escolha a linha do profissional para ver os lançamentos.")
            return
        dialogo = DialogoDetalheComissao(self.janela, identificador, self.resumo.inicio,
                                         self.resumo.fim)
        dialogo.exec()

    # ------------------------------------------------------------- saída
    def executar_acao_principal(self) -> None:
        self._exportar()

    def _linhas_exportacao(self) -> list[dict]:
        assert self.resumo is not None
        return [{
            "Profissional": p.nome,
            "Função": p.cargo,
            "Atendimentos": p.atendimentos,
            "Receita de serviços": f"{p.receita_servicos:.2f}".replace(".", ","),
            "Percentual serviço": f"{p.percentual_servicos:.1f}".replace(".", ","),
            "Comissão de serviços": f"{p.comissao_servicos:.2f}".replace(".", ","),
            "Vendas": p.vendas,
            "Receita de produtos": f"{p.receita_produtos:.2f}".replace(".", ","),
            "Percentual produto": f"{p.percentual_produtos:.1f}".replace(".", ","),
            "Comissão de produtos": f"{p.comissao_produtos:.2f}".replace(".", ","),
            "Total de comissão": f"{p.total_comissao:.2f}".replace(".", ","),
        } for p in self.resumo.profissionais if (p.atendimentos or p.vendas)]

    def _exportar(self) -> None:
        if self.resumo is None:
            return
        caminho, _ = QFileDialog.getSaveFileName(
            self, "Exportar comissões", str(config.DATA_DIR / "comissoes.csv"), "CSV (*.csv)")
        if not caminho:
            return
        linhas = self._linhas_exportacao()
        backup.exportar_csv(linhas, caminho)
        QMessageBox.information(self, "Exportação concluída",
                                f"{len(linhas)} profissional(is) exportado(s) para:\n{caminho}")

    def _salvar_pdf(self) -> None:
        if self.resumo is None:
            return
        sugestao = (f"comissoes_{self.resumo.inicio:%Y%m}_a_{self.resumo.fim:%Y%m%d}.pdf")
        caminho, _ = QFileDialog.getSaveFileName(
            self, "Salvar folha de comissões", str(Path.home() / sugestao), "PDF (*.pdf)")
        if not caminho:
            return
        html = impressao.folha_comissoes_html(self.resumo, impressao.empresas_dados(self.bd))
        impressao.salvar_pdf(html, caminho)
        QMessageBox.information(self, "Folha gerada",
                                f"Arquivo criado em:\n{caminho}")


class DialogoDetalheComissao(QDialog):
    """Lançamentos que compõem a comissão de um profissional."""

    def __init__(self, janela, profissional_id: int, inicio: date, fim: date):
        super().__init__(janela)
        from app.db.repositories import ProfissionalRepo

        self.janela = janela
        self.bd = janela.bd
        self.setWindowTitle("Lançamentos da comissão")
        self.setMinimumSize(760, 560)
        self.setStyleSheet(f"QDialog {{ background: {theme.cor('bg')}; }}")

        profissional = ProfissionalRepo(self.bd).obter(profissional_id)
        linhas_painel = servico_comissoes.detalhe(self.bd, profissional_id, inicio, fim)

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(20, 18, 20, 18)
        raiz.setSpacing(12)

        cartao = Card()
        topo = QHBoxLayout()
        topo.addWidget(Avatar(profissional.iniciais if profissional else "?",
                              profissional.cor if profissional else theme.cor("primary"),
                              utils.fundo_suave(profissional.cor if profissional else "#2563EB"), 44))
        textos = QVBoxLayout()
        textos.setSpacing(0)
        nome = QLabel(profissional.nome if profissional else "—")
        nome.setStyleSheet("font-size: 16px; font-weight: 700;")
        textos.addWidget(nome)
        textos.addWidget(rotulo(
            f"{utils.data_br(inicio)} a {utils.data_br(fim)}", "SubTitulo"))
        topo.addLayout(textos)
        topo.addStretch(1)
        if profissional:
            topo.addWidget(Chip(f"Serviço {profissional.comissao_pct:.0f}% · "
                                f"Produto {profissional.comissao_produtos_pct:.0f}%",
                                theme.cor("primary"), theme.cor("primary_l"), False))
        cartao.corpo().addLayout(topo)
        cartao.corpo().addWidget(Divisor())

        tabela_detalhe = tabela(["DATA", "LANÇAMENTO", "TIPO", "VALOR", "REFERÊNCIA"],
                                [90, 300, 90, 120, 140])
        total_servico = total_produto = 0.0
        for registro in linhas_painel:
            linha = tabela_detalhe.rowCount()
            tabela_detalhe.insertRow(linha)
            tabela_detalhe.setItem(linha, 0, item(utils.data_br(registro["data"])))
            tabela_detalhe.setItem(linha, 1, item(registro["descricao"]))
            tipo = "Serviço" if registro["tipo"] == "servico" else "Produto"
            tabela_detalhe.setItem(linha, 2, item(
                tipo, cor=theme.cor("green") if tipo == "Serviço" else theme.cor("purple")))
            tabela_detalhe.setItem(linha, 3, item(
                utils.moeda(registro["valor"]), alinhamento=Qt.AlignRight | Qt.AlignVCenter))
            tabela_detalhe.setItem(linha, 4, item(registro["referencia"]))
            if tipo == "Serviço":
                total_servico += registro["valor"]
            else:
                total_produto += registro["valor"]
        cartao.corpo().addWidget(tabela_detalhe, 1)

        if profissional:
            base_servico = total_servico * float(profissional.comissao_pct) / 100
            base_produto = total_produto * float(profissional.comissao_produtos_pct) / 100
            resumo = QLabel(
                f"Serviços {utils.moeda(total_servico)} → comissão "
                f"{utils.moeda(base_servico)} ({profissional.comissao_pct:.1f}%)   ·   "
                f"Produtos {utils.moeda(total_produto)} → comissão "
                f"{utils.moeda(base_produto)} ({profissional.comissao_produtos_pct:.1f}%)   ·   "
                f"Total {utils.moeda(base_servico + base_produto)}")
            resumo.setStyleSheet("font-weight: 600;")
            cartao.corpo().addWidget(resumo)
        raiz.addWidget(cartao, 1)

        rodape = QHBoxLayout()
        rodape.addStretch(1)
        b_pdf = botao("Salvar em PDF", "download")
        b_pdf.clicked.connect(lambda: self._salvar_pdf(linhas_painel, profissional, inicio, fim))
        rodape.addWidget(b_pdf)
        fechar = botao_primario("Fechar", "check")
        fechar.clicked.connect(self.accept)
        rodape.addWidget(fechar)
        raiz.addLayout(rodape)

    def _salvar_pdf(self, linhas_painel, profissional, inicio, fim) -> None:
        sugestao = f"comissao_{(profissional.nome if profissional else 'profissional').split()[0].lower()}.pdf"
        caminho, _ = QFileDialog.getSaveFileName(
            self, "Salvar conferência", str(Path.home() / sugestao), "PDF (*.pdf)")
        if not caminho:
            return
        html = impressao.detalhe_comissao_html(
            profissional, linhas_painel, inicio, fim, impressao.empresas_dados(self.bd))
        impressao.salvar_pdf(html, caminho)
        QMessageBox.information(self, "Conferência salva", f"Arquivo criado em:\n{caminho}")
